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

## Rotina de uma nota nova

1. O autor escreve a nota no caderno; a operadora digita num `.docx` e o autor aprova.
2. No Claude Code, aberto nesta pasta, a operadora diz "publicar nota" e entrega o `.docx`, a data do caderno e, se houver, a foto da capa da obra lida.
3. O roteiro (`.claude/skills/publicar-nota/SKILL.md`) converte o texto sem alterá-lo, lista as dúvidas de digitação para conferir com o autor, propõe trecho para a imagem e procura o link da obra.
4. A operadora confere a pré-visualização e diz "pode publicar". O site se atualiza sozinho em poucos minutos.
5. O comando `pieces` entrega, em `divulgacao/`, a capa de divulgação, com o símbolo e o nome do blog (`capa-de-divulgacao.png`), a mensagem para WhatsApp e LinkedIn, a legenda do Instagram e, como opção, a imagem com o trecho da nota (`imagem-com-trecho.png`). O título da nota vai no texto, não na imagem principal. A divulgação é feita à mão.

## Comandos

Rodam nesta pasta, com `.venv\Scripts\python -m bdv <comando>`:

| Comando | O que faz |
|---|---|
| `check` | Valida todas as notas e confere a identidade de commit. |
| `build --out PASTA` | Monta o site numa pasta nova ou vazia. |
| `preview` | Monta o site numa pasta temporária nova e diz como abri-lo no navegador. |
| `doubts ARQUIVO` | Lista dúvidas de digitação de um `.docx` ou de uma nota. Só aponta; não corrige. |
| `pieces AAAA-MM-DD-slug` | Grava a imagem e os textos de divulgação de uma nota. |

## Música da nota

O campo opcional `music` do `index.md` (`title`, `artist`, `url` de um vídeo do YouTube ou de uma faixa do Spotify) põe um tocador entre o título e o texto. Ele vem fechado e só carrega conteúdo do serviço de música quando o leitor o abre. O site continua sem script próprio.

## Vídeo depois do texto

O campo opcional `video` do `index.md` (`title`, `credit` e `url` de um vídeo do YouTube) põe, depois do texto do autor, um bloco "PARA ASSISTIR" com o tocador. Como o da música, ele vem fechado e só carrega o YouTube quando o leitor o abre. O vídeo nunca entra no corpo da nota, que continua só com as palavras do autor.

## Corrigir uma nota já publicada

A correção é manual, de propósito: nenhum comando reescreve uma nota.

1. Edite à mão o `index.md` da nota, sem mudar `date` nem `slug` (o endereço publicado não pode mudar).
2. `python -m bdv check` e depois `python -m bdv preview`, para conferir.
3. Commit e push: `git commit -m "note: AAAA-MM-DD slug (correção)"`.
4. Se a correção atingiu o título ou o trecho da imagem, rode `pieces` de novo: as peças novas saem numa pasta com final `-2`, e as antigas ficam onde estavam.

O git guarda a versão anterior de cada nota.

## Regras do projeto

- As palavras do autor nunca são alteradas por programa.
- Nenhum comando apaga ou sobrescreve arquivo.
- O repositório é público: só entra aqui o que já é público.
