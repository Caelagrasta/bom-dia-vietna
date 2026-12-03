# Bom dia, Vietnã

Site de notas diárias de Caetano Lagrasta Neto: <https://bomdiavietna.blog.br>.

As notas ficam em `notes/`, uma pasta por nota. O pacote `bdv` (em `src/`) valida as notas, monta o site e gera as peças de divulgação.

## Preparar o ambiente

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
.venv\Scripts\python -m pytest
```

## Regras do projeto

- As palavras do autor nunca são alteradas por programa.
- Nenhum comando apaga ou sobrescreve arquivo.
- O repositório é público: só entra aqui o que já é público.
