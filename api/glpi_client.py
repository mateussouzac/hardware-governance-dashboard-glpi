import os
import json
import requests
import concurrent.futures
from datetime import datetime, timedelta
from flask import Flask, jsonify, request, render_template
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
CORS(app)

# Variáveis de ambiente
base_url = os.getenv("GLPI_URL")
app_token = os.getenv("GLPI_APP_TOKEN")
user_token = os.getenv("GLPI_USER_TOKEN")
CACHE_FILE = 'cache_hardware.json'
MOCK_FILE = 'dados_falsos.json'


@app.route('/', methods=['GET'])
def index():
    """Rende a interface principal do dashboard."""
    return render_template('index.html')


def get_hardware_info(pc_id, headers):
    """Obtém as informações de CPU, RAM e SO diretamente da API do GLPI."""
    ram_mb = 0
    cpu_name = "Desconhecido"
    os_name = "Desconhecido"
    
    # Consulta de Memória RAM
    res_ram = requests.get(f"{base_url}/Computer/{pc_id}/Item_DeviceMemory?expand_dropdowns=true", headers=headers)
    if res_ram.status_code in [200, 206]:
        for pente in res_ram.json():
            tamanho = pente.get('size', 0)
            if tamanho: 
                ram_mb += int(tamanho)
                
    # Consulta de Processador
    res_cpu = requests.get(f"{base_url}/Computer/{pc_id}/Item_DeviceProcessor?expand_dropdowns=true", headers=headers)
    if res_cpu.status_code in [200, 206] and res_cpu.json():
        cpu = res_cpu.json()[0]
        cpu_name = cpu.get('deviceprocessors_id') or cpu.get('designation') or "Desconhecido"

    # Consulta de Sistema Operacional
    res_os = requests.get(f"{base_url}/Computer/{pc_id}/Item_OperatingSystem?expand_dropdowns=true", headers=headers)
    if res_os.status_code in [200, 206] and res_os.json():
        so = res_os.json()[0]
        os_name = so.get('operatingsystems_id') or so.get('name') or "Desconhecido"
            
    return cpu_name, ram_mb, os_name


def processar_pc(pc, headers):
    """Aplica as regras de negócio e classifica o status do hardware."""
    nome = pc.get('name', 'Sem nome').strip()
    pc_id = pc['id']
    
    # Ignorar equipamentos classificados como servidores
    status_glpi = pc.get('states_id') or "Desconhecido"
    if "servidor" in status_glpi.lower() or "server" in status_glpi.lower():
        return None

    cpu, ram_mb, so = get_hardware_info(pc_id, headers)
    setor = pc.get('groups_id') or "Sem Setor"
    usuario_alt = pc.get('contact') or pc.get('users_id') or "Não atribuído"

    so_clean = so.lower()
    cpu_lower = cpu.lower()
    ram_gb = ram_mb / 1024

    status_cpu = 'bom'
    status_ram = 'bom'

    # Identificação de sistemas operacionais obsoletos
    sistemas_obsoletos = ['10', '7', '8', '8.1', 'vista', 'xp', '2008', '2012']
    status_so = 'ruim' if any(x in so_clean for x in sistemas_obsoletos) else 'bom'

    # Classificação de gerações de processadores
    cpu_obsoleta = any(x in cpu_lower for x in ['celeron', 'pentium', 'core 2', 'i3-2', 'i3-3', 'i3-4', 'i3-5', 'i5-2', 'i5-3', 'i5-4'])
    cpu_intermediaria = any(x in cpu_lower for x in ['i3-6', 'i3-7', 'i5-5', 'i5-6', 'i5-7', 'i7-4', 'i7-5', 'i7-6', 'i7-7'])

    # --- MATRIZ DE DECISÃO DE HARDWARE ---
    if cpu_obsoleta:
        status_cpu = 'ruim'
        if ram_gb < 7.5:
            status_ram = 'ruim'
            
    elif cpu_intermediaria:
        # Requisito de memória RAM baseada no Sistema Operacional (Win 11)
        if '11' in so_clean and ram_gb < 15.0:
            status_ram = 'ruim' 
        elif ram_gb < 7.5:
            status_ram = 'ruim'
            
    else:
        # Configuração mínima aceitável para CPUs modernas
        if ram_gb < 7.5:
            status_ram = 'ruim'

    # --- REGRAS ESPECÍFICAS DE DEPARTAMENTO ---
    # Setores com softwares de alta carga necessitam de no mínimo 16GB RAM
    if 'engenharia' in setor.lower() and ram_gb < 15.0:
        status_ram = 'ruim'

    # Consolidação do status global do equipamento
    if status_so == 'ruim' or status_cpu == 'ruim' or status_ram == 'ruim':
        status_geral = 'alerta'
    else:
        status_geral = 'ok'

    return {
        "id": pc_id,
        "nome": nome,
        "usuario": usuario_alt,
        "setor": setor,                  
        "status_glpi": status_glpi,      
        "cpu": cpu,
        "ram_gb": round(ram_gb, 1),
        "so": so,
        "status_cpu": status_cpu,
        "status_ram": status_ram,
        "status_so": status_so,
        "status_geral": status_geral
    }


@app.route('/api/hardware', methods=['GET'])
def api_hardware():
    """Endpoint principal para fornecimento dos dados do parque de máquinas."""
    
    # 1. Modo de Demonstração (Portfólio/Desenvolvimento)
    if not base_url:
        print("[INFO] Credenciais do GLPI não encontradas. Carregando modo de demonstração (Mock).")
        if os.path.exists(MOCK_FILE):
            with open(MOCK_FILE, 'r', encoding='utf-8') as f:
                return jsonify(json.load(f))
        return jsonify({"erro": "Arquivo de mock não encontrado."}), 404

    force_sync = request.args.get('force', 'false').lower() == 'true'
    
    # 2. Gerenciamento de Cache Local
    if os.path.exists(CACHE_FILE) and not force_sync:
        data_modificacao = datetime.fromtimestamp(os.path.getmtime(CACHE_FILE))
        
        # Define a validade do cache para 7 dias
        if datetime.now() - data_modificacao < timedelta(days=7):
            print("[INFO] Retornando dados a partir do cache local.")
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                return jsonify(json.load(f))

    print("[INFO] Iniciando sincronização via API do GLPI...")

    # 3. Autenticação e Sincronização com o GLPI
    headers = {"App-Token": app_token, "Content-Type": "application/json"}
    
    res_init = requests.get(f"{base_url}/initSession?user_token={user_token}", headers=headers)
    if res_init.status_code != 200: 
        return jsonify({"erro": "Falha na autenticação com o GLPI"}), 500
    
    headers["Session-Token"] = res_init.json().get("session_token")
    requests.post(f"{base_url}/changeActiveEntities", headers=headers, json={"entities_id": "all", "is_recursive": True})
    
    res_comp = requests.get(f"{base_url}/Computer?expand_dropdowns=true&range=0-1000", headers=headers)
    if res_comp.status_code not in [200, 206]: 
        return jsonify({"erro": "Falha ao consultar recursos"}), 500
        
    lista_computadores = res_comp.json()
    dados_processados = []
    
    # Processamento assíncrono para ganho de performance
    with concurrent.futures.ThreadPoolExecutor(max_workers=15) as executor:
        futuros = [executor.submit(processar_pc, pc, headers) for pc in lista_computadores]
        for futuro in concurrent.futures.as_completed(futuros):
            resultado = futuro.result()
            if resultado is not None: 
                dados_processados.append(resultado)

    # 4. Saneamento e Deduplicação de Dados
    melhores_pcs = {}
    
    for pc in dados_processados:
        nome_limpo = str(pc['nome']).strip().upper().split('.')[0]
        pc['nome'] = nome_limpo 
        
        # Calcula um score de completude para evitar sobreposição por registros vazios
        pontuacao = 0
        if pc['cpu'] != "Desconhecido": pontuacao += 1
        if pc['ram_gb'] > 0: pontuacao += 1
        if pc['so'] != "Desconhecido": pontuacao += 1
        if pc['usuario'] != "Não atribuído": pontuacao += 1
        
        pc['pontuacao'] = pontuacao
        
        if nome_limpo not in melhores_pcs:
            melhores_pcs[nome_limpo] = pc
        else:
            if pc['pontuacao'] > melhores_pcs[nome_limpo]['pontuacao']:
                melhores_pcs[nome_limpo] = pc

    dados_finais = []
    for pc in melhores_pcs.values():
        pc.pop('pontuacao', None) 
        dados_finais.append(pc)
        
    requests.get(f"{base_url}/killSession", headers=headers)
    
    # 5. Atualização do Cache
    print("[INFO] Sincronização concluída com sucesso. Atualizando cache.")
    with open(CACHE_FILE, 'w', encoding='utf-8') as f:
        json.dump(dados_finais, f, ensure_ascii=False, indent=4)
        
    return jsonify(dados_finais)   


if __name__ == '__main__':
    from waitress import serve
    
    print("[INFO] Servidor Web (Waitress) iniciado.")
    print("[INFO] Escutando na porta 5000...")
    serve(app, host='0.0.0.0', port=5000)