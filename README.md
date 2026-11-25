# M.J. Structural Tools v1.2

Aplicação de apoio ao dimensionamento de secções transversais de betão armado e à avaliação da sua resistência à flexão, criada no âmbito da minha Dissertação de Mestrado na UPV.

**Dedicado à memória de Marttinelle Jr.**

A ferramenta permite a engenheiros e estudantes de engenharia civil realizar cálculos de forma rápida e precisa, gerando memórias de cálculo detalhadas e representações gráficas das secções.

![Screenshot da Página Principal](docs/images/menu_principal.png)

## Funcionalidades

- **Vigas | Flexão Simples — dimensionamento:** determinação das áreas de armadura longitudinal requeridas e dos parâmetros de equilíbrio, para secções simplesmente e duplamente armadas.
- **Vigas | Flexão Simples — momento resistente:** cálculo de $M_{Rd}$ para áreas de armadura tracionada e comprimida introduzidas pelo utilizador.
- **Pilares | Flexão Composta:** determinação das áreas requeridas, eixo neutro, compatibilidade de deformações e equilíbrio das forças internas em flexão composta com compressão.
- **Representação de resultados:** diagramas de secção, deformações, tensões e forças; memória passo a passo, SVG e relatórios PDF (incluindo relatório teórico de vigas).
- **Histórico de cálculos:** consulta, identificação por ID, geração de relatórios PDF e eliminação individual ou em lote de registos.
- **Configurações do sistema:** personalização do tema (claro/escuro), cor principal, imagens de fundo/barra lateral.

## Tecnologias Utilizadas

* **Backend:** Python, Django
* **Frontend:** HTML, CSS, JavaScript (MathJax, SVG.js, Font Awesome)
* **Geração de PDF:** WeasyPrint
* **Base de Dados:** SQLite3 (padrão do Django)

## Instalação e Execução Local

Para executar este projeto no seu computador, siga os passos abaixo.

**Pré-requisitos:**
* Python 3.10 ou superior
* Git

**Passos:**

1.  **Clonar o repositório:**
    ```bash
    git clone https://github.com/Hmarttinelle/M.J_Structural_Tools.git
    ```

2.  **Navegar para a pasta do projeto:**
    ```bash
    cd M.J_Structural_Tools
    ```

3.  **Criar e ativar um ambiente virtual:**
    ```powershell
    # Criar o ambiente
    python -m venv venv

    # Ativar no Windows (PowerShell)
    .\venv\Scripts\Activate.ps1

    # Ativar no Windows (CMD)
    .\venv\Scripts\activate.bat
    ```
    ```bash
    # Ativar no macOS/Linux
    source venv/bin/activate
    ```

4.  **Instalar as dependências:**
    ```bash
    pip install -r requirements.txt
    ```

5.  **Aplicar as migrações da base de dados:**
    ```bash
    python manage.py migrate
    ```

6.  **Verificar a configuração e os testes (opcional):**
    ```bash
    python manage.py check
    python manage.py test
    ```

7.  **Executar o servidor de desenvolvimento:**
    ```bash
    python manage.py runserver
    ```

8.  Aceda à aplicação no seu navegador através do endereço: `http://127.0.0.1:8000/`

---

## Estrutura do Projeto

* `projeto_estrutural/`: Contém as configurações principais do projeto Django (`settings.py`, `urls.py`, `wsgi.py`, `asgi.py`).
* `calculos/`: A aplicação principal do Django onde toda a lógica está implementada.
    * `services/`: Módulos Python com os algoritmos de cálculo para cada tipo de elemento, formatação e histórico.
    * `static/`: Ficheiros estáticos (folha de estilos `style.css` e fotografias dos módulos).
    * `templates/`: Ficheiros HTML que definem a interface da aplicação e os relatórios PDF.
    * `templatetags/`: Filtros e utilitários personalizados para os templates.
    * `models.py`, `forms.py`, `views.py`, `urls.py`, `tests.py`: Modelos de dados, formulários, controladores, rotas e testes automatizados.
* `docs/images/`: Capturas de ecrã utilizadas na documentação.
* `.env.example`: Exemplo de variáveis de ambiente para configuração em produção.
* `manage.py`: Utilitário de linha de comandos do Django.
* `requirements.txt`: Lista de todas as dependências do projeto.

## Nota técnica

Os resultados são obtidos segundo os modelos resistentes implementados e devem ser interpretados juntamente com as hipóteses de cálculo e as verificações indicadas em cada módulo. A aplicação é uma ferramenta de apoio técnico e académico.

## Autor

**Helder Silva** - *Projeto desenvolvido para a Dissertação do Mestrado - UPV - 2026*

**Email:** *helder.marttinelle@gmail.com*
