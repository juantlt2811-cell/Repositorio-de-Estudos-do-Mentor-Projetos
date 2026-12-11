# Mentor Projetos

Agente de IA que ajuda estudantes universitários a praticar com projetos reais: ele gera o desafio do mês de cada matéria, de acordo com o semestre do aluno, e **avalia** o que o aluno entregou (README e repositório), sugerindo melhorias. O aluno escreve o projeto; o agente não escreve a solução e não dá nota.

> Status: MVP em construção, para demonstração em 12/12.

## Como funciona

1. **Ingestão:** lê o plano de ensino (PDF) e extrai o mapa de tópicos da matéria.
2. **Gerador:** cria o desafio do mês, com requisitos, critérios e missão de Git.
3. **Avaliador:** revisa o README do aluno e devolve até 5 sugestões, sem reescrever o texto.

## Arquitetura

Clean Architecture (portas e adaptadores). As dependências apontam sempre para dentro.

```
mentor/
├── domain/           # entidades e regras puras
├── application/      # casos de uso e portas (interfaces)
├── infrastructure/   # adaptadores: provedores de IA, sanitizador, logs
└── interface/        # interface com o usuário (Streamlit)
```

Os testes de arquitetura (`tests/test_arquitetura.py`) fazem a regra valer: `domain` não importa nenhuma outra camada e `application` não conhece a infraestrutura.

## Proteção de dados

- O aluno é identificado só por uma referência pseudônima (`aluno_ref`).
- Tudo que vai para o provedor de IA passa por `ProvedorProtegido`, que limpa dados pessoais e **bloqueia o envio** se ainda restar algum (falha fechada).
- A demonstração usa apenas PDFs e perfis fictícios.

## Como rodar o app

Com o ambiente ativado (veja abaixo), na raiz do projeto:

```bash
python -m streamlit run mentor/interface/app.py
```

Por padrão o app roda em **modo offline**: as respostas são simuladas por regras simples, sem internet e sem chave. Serve para demonstrar o fluxo, não é avaliação de verdade.

Para usar o Gemini (plano gratuito, **apenas dados fictícios**), copie `.env.example` para `.env`, preencha `MENTOR_MODO=gemini`, `GEMINI_API_KEY` e `GEMINI_MODEL`, e carregue essas variáveis no terminal antes de rodar. `GEMINI_MODEL` aceita vários modelos separados por vírgula, em ordem de preferência: se um deixar de responder (aposentado, cota ou instabilidade), o próximo da lista é usado, e o modelo que respondeu fica registrado nos logs. O `.env` nunca vai para o Git.

## Calibração dos prompts

Os prompts precisam ser testados com o modelo real. O roteiro usa apenas material **fictício** (`calibracao/cenarios.py`), faz cerca de 10 chamadas e confere: formato das respostas, qualidade do mapa, do desafio e do feedback, resistência a instruções escondidas no material e no README, e remoção de dados pessoais.

```bash
python -m calibracao.executar
```

Cada rodada grava o próprio relatório em `data/calibracao/AAAA-MM-DD_HHMMSS.md` (pasta ignorada pelo Git) e acrescenta uma linha em `data/calibracao/historico.md`, com data, modelos configurados e que responderam, versões dos prompts, commit do código (`+` indica alterações não commitadas), contagem OK/atenção/falha, chamadas e duração. Relatórios antigos nunca são sobrescritos. Para versionar o histórico, use `--pasta docs/calibracao`. Em modo offline o roteiro só valida a si mesmo.

## Ambiente de desenvolvimento

O projeto usa um ambiente virtual (`.venv`) para isolar as dependências. Ele não é versionado.

```bash
python -m venv .venv
source .venv/bin/activate         # Linux e macOS
.venv\Scripts\Activate.ps1        # Windows (PowerShell)
python -m pip install -r requirements-dev.txt   # inclui as dependências de execução
```

## Como rodar os testes

Com o ambiente ativado:

```bash
python -m pytest
```

## Convenção de commits

Usamos [Conventional Commits](https://www.conventionalcommits.org/pt-br/): `feat`, `fix`, `docs`, `test`, `chore`, `refactor`, com escopo opcional (por exemplo, `feat(domain): ...`).

## Transparência sobre o uso de IA

Este projeto é desenvolvido com apoio do Claude (Anthropic), e isso está registrado no histórico: os commits iniciais levam a marca `Co-Authored-By: Claude`.

- **Base gerada pelo Claude:** a arquitetura em camadas, as entidades do domínio, as portas, o sanitizador, o provedor protegido e os testes iniciais.
- **O que eu faço:** estudar cada camada, escrever as próximas partes do código e abrir os pull requests, com o Claude revisando.
- **Por que declarar:** o objetivo do projeto é ensinar estudantes a aprender com IA sem copiar, então ele precisa ser transparente sobre o próprio uso de IA.
