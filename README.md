# Sistema de Gestão da Enfermaria Escolar

Aplicação web para apoiar o atendimento de enfermagem em escolas. O sistema reúne cadastros, registros de ocorrências e relatórios em uma interface acessível por navegador, com uma API Python e banco de dados PostgreSQL.

## Funcionalidades

- Autenticação com perfis de acesso de administração, enfermagem e professoras.
- Separação de dados por escola e gerenciamento de usuários.
- Painel com indicadores e gráficos.
- Cadastro e consulta de alunos, turmas, salas, professoras, profissionais de enfermagem, responsáveis e tipos de ocorrência.
- Registro e acompanhamento de atendimentos, incluindo histórico do aluno.
- Relatórios em PDF por período e por aluno.

## Perfis de acesso

- **ADMIN:** administração de usuários e acesso completo aos registros da própria escola.
- **ENFERMAGEM:** consulta e gestão dos cadastros e registros clínicos da própria escola.
- **PROFESSORA:** leitura dos dados básicos e dos cuidados essenciais dos alunos atualmente matriculados nas turmas vinculadas ao seu cadastro. Não acessa contatos de responsáveis, históricos clínicos, atendimentos individuais ou categorias clínicas; painel e relatórios mostram apenas indicadores agregados das turmas atribuídas.

## Tecnologias

- **Backend:** Python 3.12+, FastAPI, SQLAlchemy, PostgreSQL, JWT, Passlib/bcrypt e ReportLab.
- **Frontend:** HTML, CSS e JavaScript sem etapa de build; Chart.js para gráficos.
- **Deploy:** imagem Docker para o backend e arquivos estáticos para o frontend.

## Estrutura

```text
backend/   API, modelos, rotas, configuração e Dockerfile
banco/     esquema inicial e migrações PostgreSQL
frontend/  interface web, estilos, scripts e ilustrações
```

## Requisitos

- Python 3.12 ou superior.
- PostgreSQL acessível pelo backend.
- Um navegador moderno.

## Instalação e execução local

### 1. Preparar o banco

Crie um banco PostgreSQL e execute os scripts nesta ordem:

1. `banco/estrutura.sql`
2. `banco/migracao_multi_escola.sql`
3. `banco/migracao_responsavel_escola.sql`
4. `banco/migracao_permissoes_professora.sql`

A migração multi-escola cria um registro inicial chamado **Escola Inicial**. Ajuste esse nome no script antes de executá-lo, se necessário. Ao aplicar migrações a uma instalação existente, faça backup do banco e revise os comentários e verificações de cada script antes de continuar.

A última migração é aditiva e preserva os registros existentes. Após aplicá-la, um administrador deve vincular cada conta de professora ao cadastro correspondente e conferir/preencher `cuidados_essenciais`. Contas de professora sem vínculo não recebem acesso aos dados. Os valores antigos de condições de saúde e observações não são copiados automaticamente para esse campo.

### 2. Configurar e iniciar o backend

Copie `backend/.env.example` para `backend/.env` e preencha as configurações:

- `DATABASE_URL`: URL de conexão do PostgreSQL.
- `SECRET_KEY`: chave aleatória forte para assinar tokens JWT.
- `ALLOWED_ORIGINS`: origens do frontend autorizadas a acessar a API, separadas por vírgula.

Gere uma chave com:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

No PowerShell:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

No macOS/Linux:

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
if [ ! -f .env ]; then cp .env.example .env; fi
```

Edite `backend/.env` com os valores do seu ambiente e, ainda dentro de `backend/`, inicie a API:

```bash
uvicorn app.main:app --reload
```

A API ficará disponível em `http://localhost:8000` e a documentação interativa em `http://localhost:8000/docs`.

Para criar ou atualizar um usuário administrador, execute `python criar.py` dentro de `backend/`. O script solicita login e senha; se houver mais de uma escola, também solicita o identificador da escola. Opcionalmente, informe esse identificador como argumento: `python criar.py 1`.

### 3. Iniciar o frontend

Na raiz do repositório, sirva os arquivos estáticos:

```bash
python -m http.server 5500 --directory frontend
```

Acesse `http://localhost:5500`. O endereço da API é configurado em `frontend/js/config.js`; para desenvolvimento local, use `http://localhost:8000`. Configure também `ALLOWED_ORIGINS=http://localhost:5500` no ambiente do backend.

## Testes

Com o ambiente virtual ativado, dentro de `backend/`, execute:

```bash
python -m unittest discover -s tests -v
```

Os testes de autorização usam um banco SQLite em memória e dados fictícios; não acessam o banco configurado para a aplicação.

## Deploy

O backend inclui `backend/Dockerfile` e pode ser publicado em um serviço compatível com Docker, usando `backend/` como diretório raiz. Configure `DATABASE_URL`, `SECRET_KEY` e `ALLOWED_ORIGINS` no provedor de hospedagem; em produção, restrinja as origens à URL real do frontend.

O frontend pode ser publicado em um serviço de hospedagem estática com `frontend/` como diretório de publicação. Antes do deploy, ajuste `frontend/js/config.js` para apontar à URL pública da API. Não coloque credenciais no código do frontend nem versione o arquivo `backend/.env`.

## Segurança e privacidade

O sistema pode armazenar dados pessoais e informações de saúde de alunos. Use apenas em ambiente autorizado, proteja o banco e as credenciais, restrinja o acesso à API e observe os requisitos de privacidade e proteção de dados aplicáveis. Não inclua dados reais de alunos, responsáveis ou profissionais neste repositório.
