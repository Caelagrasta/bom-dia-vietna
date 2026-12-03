# Bom dia, Vietnã

Site de notas diárias de Caetano Lagrasta Neto: <https://bomdiavietna.blog.br>.

## Quem fez o quê

As notas são pensadas e escritas à mão por Caetano Lagrasta Neto, em cadernos, como ele faz desde 1964. O texto é digitado e publicado sem que nenhum programa altere uma palavra.

A estrutura de fundo (o programa que monta o site, as páginas, as imagens de divulgação) foi feita pelo Claude, da Anthropic. No histórico, os registros de código levam a coautoria do Claude; os registros que publicam notas (`note: …`) não levam, porque o texto é só do autor.

## Como funciona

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
