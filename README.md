# 📊 IT Hardware Governance Dashboard

Um painel executivo inteligente para monitoramento e tomada de decisão sobre o parque de máquinas (Hardware) de uma empresa, integrado via API.

## 🎯 O Problema que este projeto resolve
Em empresas médias e grandes, identificar quais computadores precisam de upgrade de memória ou descarte gera muito trabalho manual. Este dashboard consome os dados brutos de um sistema de inventário, aplica regras de negócio no Back-end (Python) e entrega uma Visão Executiva clara para a diretoria aprovar orçamentos.

## 🚀 Funcionalidades
* **Matriz de Decisão Automática:** O algoritmo cruza dados de CPU + RAM + Sistema Operacional para classificar se a máquina está "Saudável", na "Fila de Upgrade" ou no "Descarte".
* **Regras de Negócio por Setor:** Setores que usam softwares pesados (como Engenharia) possuem réguas de exigência de hardware diferenciadas.
* **Visão Executiva (KPIs):** Gráficos interativos gerados com Chart.js demonstrando o envelhecimento do parque e impacto financeiro.

## 🛠️ Tecnologias Utilizadas
* **Back-end:** Python (Flask, Requests) para consumo de API externa e tratamento de dados.
* **Front-end:** HTML5, CSS3 (Glassmorphism), JavaScript (Vanilla).
* **Data Visualization:** Chart.js

## ⚙️ Como rodar o projeto localmente 
1. Clone o repositório: `git clone https://github.com/seu-usuario/hardware-dashboard-glpi.git`
2. Instale as dependências: `pip install flask requests`
3. Por padrão, se o sistema não encontrar o arquivo .env com credenciais válidas, ele lerá automaticamente o arquivo dados_falsos.json. Este arquivo simula um parque de máquinas com diferentes cenários (máquinas obsoletas, setores pesados, SO sem suporte) para demonstrar os filtros e gráficos em ação.
4. Execute o servidor: `python glpi_client.py`
5. Acesse no navegador: `http://localhost:5000`

## ⚙️ Modo de Produção
1. Na raiz do projeto, renomeie o arquivo .env.example para .env e preencha as credenciais do seu GLPI.
2. Reinicie o servidor Python e clique em "Forçar Sincronização" no painel web para baixar os dados reais.


*(Nota: O projeto está configurado com um arquivo de Mock de dados para demonstração. Para conectar a um servidor real, insira as credenciais no arquivo Python).*
