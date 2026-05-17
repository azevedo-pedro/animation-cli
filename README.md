# animation-cli

CLI interativa para buscar e baixar animes do site [animesdigital.org](https://animesdigital.org), com suporte a download de séries completas ou episódios individuais.

---

## O que é

`animation-cli` é uma ferramenta de linha de comando escrita em Python que automatiza o processo de busca e download de animes. Ela combina uma interface interativa no terminal com um motor de download robusto que usa `yt-dlp` como estratégia principal e scraping manual como fallback.

---

## Funcionalidades

- **Busca integrada**: pesquisa animes diretamente no site pelo nome e exibe os resultados no terminal
- **Download por link**: cola a URL de uma série ou episódio e inicia o download imediatamente
- **Seleção de episódio**: baixa todos os episódios de uma série ou apenas um específico
- **Estratégia dupla de download**:
  - Tenta `yt-dlp` primeiro (mais rápido, suporta vários formatos)
  - Faz scraping manual como fallback se o `yt-dlp` não suportar o site
- **Extração de streams**: detecta links de vídeo em iframes, tags `<video>`, HLS (`.m3u8`) e MP4 direto
- **Organização automática dos arquivos**: salva os downloads em uma estrutura padronizada de diretórios
- **Auto-instalação de dependências**: instala os pacotes Python necessários automaticamente na primeira execução

---

## Requisitos

- Python 3.10+
- [ffmpeg](https://ffmpeg.org/) instalado em `/opt/homebrew/bin/ffmpeg` (via Homebrew no macOS)

> As demais dependências Python são instaladas automaticamente na primeira execução.

---

## Instalação

```bash
git clone https://github.com/azevedo-pedro/animation-cli.git
cd animation-cli
```

Nenhum `pip install` manual é necessário. As dependências são instaladas automaticamente ao rodar o projeto pela primeira vez.

---

## Como usar

```bash
python3 main.py
```

Ao iniciar, o terminal exibe um menu interativo com três opções:

```
──────────────────────────────────────
  Animation CLI
  Downloads: /Users/seu-usuario/Downloads
──────────────────────────────────────

? O que deseja fazer?
  Baixar via link
  Buscar anime
  Sair
```

### Baixar via link

Cole a URL de uma página de série ou episódio do animesdigital.org. Em seguida, escolha entre baixar todos os episódios ou um episódio específico pelo número.

### Buscar anime

Digite o nome do anime. A ferramenta consulta o site, lista os resultados encontrados e permite selecionar qual baixar — com a mesma opção de episódio único ou série completa.

---

## Estrutura dos arquivos baixados

Os vídeos são salvos em `~/Downloads` com a seguinte hierarquia:

```
~/Downloads/
└── Nome da Série/
    └── Season 01/
        ├── S01E01 - Título do Episódio.mkv
        ├── S01E02 - Título do Episódio.mkv
        └── ...
```

O nome da série, número da temporada e número do episódio são extraídos automaticamente da URL e do título da página.

---

## Como funciona internamente

### `main.py`
Ponto de entrada. Renderiza o menu interativo com `questionary` e coordena os dois fluxos principais (busca e download por link).

### `crawler.py`
Motor central. Responsável por:

1. **Instalar dependências** automaticamente via `pip` se ausentes
2. **Tentar download com `yt-dlp`**: suporte a playlists, legendas embutidas e seleção de qualidade
3. **Fallback de scraping manual**:
   - Detecta se a URL é página de série (múltiplos episódios) ou episódio único
   - Extrai links de stream em iframes, buscando padrões de `.m3u8` e `.mp4`
4. **Rotear o download**:
   - Streams HLS (`.m3u8`) → `yt-dlp`
   - Arquivos diretos (`.mp4`, `.ts`) → `ffmpeg`
5. **Organizar os arquivos** no padrão `Série/Season XX/SxxExx - Título.mkv`

### `search.py`
Faz uma requisição à busca do animesdigital.org com o termo digitado e analisa o HTML retornado com `BeautifulSoup` para extrair título e URL de cada resultado.

---

## Dependências

| Pacote | Uso |
|---|---|
| `yt-dlp` | Download de vídeos e streams HLS |
| `requests` | Requisições HTTP para scraping |
| `beautifulsoup4` | Parsing de HTML das páginas |
| `questionary` | Interface interativa no terminal |

---

## Limitações

- Sites com renderização pesada via JavaScript (SPA) podem não ter o conteúdo acessível via scraping
- Conteúdo protegido por DRM não pode ser baixado
- O caminho do `ffmpeg` está fixado em `/opt/homebrew/bin/ffmpeg` — usuários em outros sistemas devem ajustar essa linha em `crawler.py`

---

## Licença

Projeto de uso pessoal e educacional.
