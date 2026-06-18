# legendas-pro — Agente revisor de legendas SRT em espanhol

Agente para **revisar e profissionalizar legendas `.srt` em espanhol**,
pensado para o fluxo do **CapCut**:

1. No CapCut, gere/exporte as legendas como arquivo **`.srt`**.
2. Rode o agente neste repositório para corrigir o texto.
3. **Reimporte o `.srt` revisado no CapCut** e continue a edição.

O agente **nunca altera os tempos** dos blocos (eles continuam batendo com o
vídeo do CapCut). Ele só ajusta o **texto**.

O contexto é um curso de artesanato em **gesso / velas aromáticas**, em
**espanhol latino (tratamento "ustedes")**. O glossário do curso já vem
incluído e pode ser ampliado.

---

## O que o agente corrige

- **Espaçamento e pontuação**: espaços duplicados, espaço antes de vírgula,
  reticências (`....` → `...`), pontuação repetida (`!!`, `??`).
- **Gaguejos da transcrição**: `vamos a a mezclar` → `vamos a mezclar`.
- **Pontuação invertida do espanhol**: adiciona `¿ … ?` e `¡ … !`.
- **Maiúsculas**: capitaliza o início de cada frase.
- **Acentos**: restaura acentos de palavras comuns sem ambiguidade
  (`tambien` → `también`, `atencion` → `atención`, ...).
- **Glossário do curso**: padroniza os termos em espanhol (e, opcionalmente,
  troca palavras em português que vazaram para o áudio).
- **Boas práticas de legendagem**: reorganiza em até 2 linhas (≤ 42
  caracteres) e gera um **relatório** de avisos (velocidade de leitura,
  linha longa, duração).

Há dois motores:

- **`rules`** (padrão, offline, sem dependências): aplica todas as regras
  acima de forma determinística.
- **`llm`** (opcional): se você tiver uma chave de API, um modelo de
  linguagem reescreve o espanhol de forma profissional usando o glossário
  como contexto (inclusive inferindo pontuação que falta na transcrição).

---

## Instalação

Requer apenas **Python 3.8+** (sem dependências externas).

```bash
# uso direto, sem instalar:
python3 -m legendas_pro --help

# ou instale o comando "legendas-pro":
pip install -e .
legendas-pro --help
```

---

## Uso básico (fluxo CapCut)

```bash
# revisa e gera "minhas_legendas.revisado.srt"
python3 -m legendas_pro minhas_legendas.srt
```

Saída de exemplo:

```
  Motor de revisão: regras
  Blocos: 7 | Alterados: 7
  Saída: minhas_legendas.revisado.srt

  Sem avisos de boas práticas.
```

Defina o nome de saída e teste com o exemplo incluído:

```bash
python3 -m legendas_pro examples/exemplo_capcut.srt -o revisado.srt
```

Antes → depois (trecho):

```
estan listos?              ->   ¿Están listos?
hoy  vamos ... el gesso    ->   Hoy vamos ... el yeso
que bonito quedo!!         ->   ¡Que bonito quedo!
tambien ... atencion       ->   También ... atención
```

Também funciona com `stdin`/`stdout` (use `-`):

```bash
cat entrada.srt | python3 -m legendas_pro - -o - > saida.srt
```

---

## Modo LLM (opcional)

```bash
export OPENAI_API_KEY="sk-..."        # ou ANTHROPIC_API_KEY="..."
python3 -m legendas_pro entrada.srt --modo llm
```

- `--modo auto` (padrão): usa o LLM se houver chave; senão, cai nas regras.
- `--modo llm`: exige a chave (erro amigável se não houver).
- `--modo rules`: força o modo offline.
- `--provedor openai|anthropic` e `--modelo <nome>` para escolher o modelo
  (padrões: `gpt-4o-mini` / `claude-3-5-sonnet-latest`).

O modo LLM mantém o **mesmo número de blocos** e os **mesmos tempos**.

---

## Opções principais

| Opção                   | Descrição                                            |
|-------------------------|------------------------------------------------------|
| `-o, --saida`           | arquivo de saída (padrão `<entrada>.revisado.srt`)   |
| `--modo`                | `auto` (padrão), `rules`, `llm`                      |
| `--sem-invertida`       | não inserir `¿ ¡`                                    |
| `--sem-acentos`         | não restaurar acentos                                |
| `--sem-glossario`       | não aplicar o glossário ES                           |
| `--sem-capitalizar`     | não capitalizar início de frase                      |
| `--corrigir-portugues`  | trocar palavras em PT que vazaram (glossário PT→ES)  |
| `--max-cpl`             | máx. caracteres por linha (padrão 42)                |
| `--max-linhas`          | máx. linhas por bloco (padrão 2)                     |
| `--max-cps`             | máx. caracteres por segundo (padrão 17)              |
| `--glossario-es`        | caminho de um glossário ES personalizado             |
| `--glossario-pt`        | caminho de um glossário PT→ES personalizado          |
| `--acentos`             | caminho de uma lista de acentos personalizada        |
| `-q, --silencioso`      | não imprimir o relatório                             |

---

## Glossários e personalização

Os arquivos ficam em `legendas_pro/config/` e são fáceis de editar
(`termo = preferido`, com comentários começando por `#`):

- **`glossary_es.txt`** — padronização do espanhol já transcrito
  (`variante = forma_preferida`). Aplicado por padrão.
- **`glossary_ptes.txt`** — glossário PT→ES do curso. Usado como contexto do
  LLM e, com `--corrigir-portugues`, para trocar palavras em português.
  Termos ambíguos (válidos em espanhol, como `forma`, `vela`, `cera`) são
  ignorados automaticamente na troca, para não errar.
- **`accents_es.txt`** — acentos a restaurar (`sem_acento = com_acento`).
  Inclui só palavras sem ambiguidade.

Acrescente novos termos conforme aparecerem nas outras aulas.

---

## Limitações do modo offline (`rules`)

- Não inventa pontuação onde a transcrição não a colocou. Se faltar o ponto
  final entre dois blocos, frases podem ficar coladas (o **modo LLM**
  resolve isso melhor).
- A restauração de acentos é conservadora: não mexe em palavras ambíguas
  (`esta/está`, `si/sí`, `tu/tú`, `como/cómo`, `que/qué`, `solo/sólo`...).

---

## Testes

```bash
python3 -m unittest discover -s tests -v
```
