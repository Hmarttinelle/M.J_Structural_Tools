# M.J. Structural Tools v1.2

Aplicação de apoio ao dimensionamento de secções transversais de betão armado e à avaliação da sua resistência à flexão.

## Funcionalidades

- **Viga — dimensionamento:** determinação das áreas de armadura longitudinal requeridas e dos parâmetros de equilíbrio, para secções simplesmente e duplamente armadas.
- **Viga — momento resistente:** cálculo de M_Rd para áreas de armadura tracionada e comprimida introduzidas pelo utilizador.
- **Pilar — flexão composta com compressão:** determinação das áreas requeridas, eixo neutro, compatibilidade de deformações e equilíbrio das forças internas.
- **Representação de resultados:** diagramas de secção, deformações, tensões e forças; memória passo a passo, SVG e relatórios PDF.
- **Histórico de cálculos:** consulta, identificação por ID, geração de relatórios e eliminação de registos.

## Execução no Windows

Conserve uma cópia de segurança de `db.sqlite3`, `media/` e `.env` antes de atualizar a aplicação.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py test
python manage.py runserver
```

O ficheiro de testes é `calculos/tests.py`. Os exercícios numéricos de referência estão documentados em `docs/CONFERENCIA_EXCEL.md` e `docs/COMPARACAO_NUMERICA.md`.

## Nota técnica

Os resultados são obtidos segundo os modelos resistentes implementados e devem ser interpretados juntamente com as hipóteses de cálculo e as verificações indicadas em cada módulo. A aplicação é uma ferramenta de apoio técnico e académico.
