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

## Como rodar os testes

```bash
python -m pip install pytest
python -m pytest
```

## Convenção de commits

Usamos [Conventional Commits](https://www.conventionalcommits.org/pt-br/): `feat`, `fix`, `docs`, `test`, `chore`, `refactor`, com escopo opcional (por exemplo, `feat(domain): ...`).
