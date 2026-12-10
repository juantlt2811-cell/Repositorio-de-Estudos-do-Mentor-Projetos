# Roteiro da demonstração (12/12)

Duração: 8 a 10 minutos, mais perguntas. Público: dois professores.

## Mensagem central

O Mentor Projetos dá a cada estudante um projeto do mês, na medida do semestre e da disciplina, e depois ajuda a melhorar o README dele, sem escrever a solução e sem dar nota. O projeto é do aluno; o agente orienta.

## Antes de começar (véspera e manhã)

- [ ] `pytest -q` passa (todos verdes).
- [ ] Calibração feita com o Gemini real e o relatório lido (`python -m calibracao.executar`, relatório em `data/calibracao.md`).
- [ ] Decidido o modo da demo: **Gemini** (só se a calibração estiver limpa e a internet for confiável) ou **offline**.
- [ ] Testado o fluxo inteiro **no computador e na rede do dia**, de ponta a ponta, uma vez.
- [ ] Arquivos da demo prontos, em `docs/demo/`: `plano_de_ensino_fundamentos_web.txt`, `readme_fraco.md`, `readme_mediano.md`, `readme_bom.md`. Todos fictícios.
- [ ] Terminal com a chave **fora da tela**: não mostre o `.env` nem o comando com a chave. Rode as variáveis antes e limpe o terminal.
- [ ] Logs da demo em arquivo novo (`$env:MENTOR_LOGS = "data/demo.sqlite3"`), para não misturar com testes.
- [ ] Capturas de tela ou vídeo curto do fluxo funcionando, como último recurso.
- [ ] Notificações do computador desligadas e abas desnecessárias fechadas.

## Como abrir o app

```powershell
# Modo Gemini (opcional). A chave só no seu terminal, nunca na tela.
$env:MENTOR_MODO = "gemini"
$env:GEMINI_API_KEY = "..."
$env:GEMINI_MODEL = "..."

python -m streamlit run mentor/interface/app.py
```

Sem as variáveis, o app abre em **modo offline** (respostas simuladas, aviso amarelo na tela).

## Roteiro

| Tempo | O que fazer | O que dizer |
|---|---|---|
| 0:00 | Slide ou fala, sem app | Estudantes precisam de projetos reais para o portfólio e para estágio. O professor raramente tem tempo para criar um projeto por aluno e comentar cada README. |
| 1:00 | Abrir o app e apontar o aviso de modo e o aviso de dados fictícios | Tudo aqui é fictício. O app diz em que modo está, para ninguém confundir simulação com avaliação real. |
| 1:30 | **Passo 1:** enviar `plano_de_ensino_fundamentos_web.txt` e gerar o mapa | O professor só envia o plano de ensino. O agente extrai os tópicos da disciplina. As disciplinas nunca se misturam. |
| 2:30 | **Passo 2:** semestre 2, equipe 1, propor desafio. Ler o título, os requisitos e os critérios | O desafio é do mês, do nível do aluno (1º ano é guiado). Todo projeto termina em portfólio: GitHub, README e um texto para o LinkedIn. |
| 3:30 | Mudar o semestre para 6 e a equipe para 3 e repetir os passos 1 e 2 | Mudar o perfil começa uma sessão nova: o mapa e o desafio são de uma disciplina e de um nível só. No 3º ano o desafio é avançado e pensa em equipe. |
| 5:00 | **Passo 3:** colar `readme_fraco.md` e avaliar | O agente aponta o que falta, em ordem de importância, no máximo 5 sugestões. Não escreve o README e não dá nota. |
| 6:00 | Colar `readme_bom.md` e avaliar | Quando o README atende os critérios, o agente diz isso. O aluno pode melhorar e reenviar quantas vezes quiser. |
| 7:00 | Falar de privacidade (ver abaixo) | O aluno é identificado só por um código. Dados pessoais são removidos antes de qualquer envio à IA. |
| 8:00 | Mostrar `pytest -q` verde (opcional) | A arquitetura é testada: por exemplo, só um arquivo pode falar com o provedor de IA. |
| 9:00 | Próximos passos e perguntas | Integração com o portal, mais tipos de entrega, piloto com colegas. |

**Ordem importa:** troque de perfil só depois de mostrar o fluxo completo. O mapa e o desafio somem ao mudar o perfil (é de propósito).

## Privacidade, em 3 frases

1. O modelo nunca recebe o código do aluno; só o texto do material e do README.
2. Antes do envio, e-mails, CPF, telefones e links de perfil são trocados por marcadores. Se ainda sobrar dado pessoal, o envio é bloqueado.
3. Os registros guardam metadados por mais tempo e o conteúdo, já sanitizado, só por 30 dias.

## Plano B

| Problema | O que fazer |
|---|---|
| Internet ou Gemini fora do ar, ou erro de cota | Feche o app, abra um terminal novo **sem** as variáveis do Gemini (`$env:MENTOR_MODO = ""`) e rode o mesmo comando. O app abre em modo offline. Diga: "agora com respostas simuladas, para mostrar o fluxo". |
| A tela travou | Atualize a página (F5). A sessão recomeça, e os arquivos da demo estão à mão. |
| O app não abre | Mostre as capturas de tela ou o vídeo curto e rode `pytest -q` para mostrar o que está construído. |
| Resposta estranha da IA | Não discuta o texto. Diga que os prompts foram calibrados só com material fictício e que o agente apoia, não decide. Reenvie. |

## Perguntas prováveis

**O aluno não vai pedir a solução para outra IA?**
Pode, e nenhum sistema impede isso. O que o Mentor faz é não entregar a solução: o prompt proíbe, as sugestões têm no máximo 400 caracteres e não trazem código. O critério "uso de IA" na rubrica do README incentiva o aluno a declarar o que usou, que é uma prática que queremos ensinar.

**A IA dá nota?**
Não. O agente apoia e o professor decide. Isso também segue o art. 20 da LGPD, sobre decisões automatizadas.

**E se a IA errar?**
As sugestões são de melhoria, não de reprovação, e o aluno pode reenviar. A resposta do modelo é validada: se vier fora do formato, o app mostra um aviso fixo e não repete o texto. Os prompts ainda precisam de calibração com mais material, e isso é dito abertamente.

**Que dados do aluno vão para a IA?**
Só o texto do README ou do material. O código do aluno não vai. E-mail, CPF, telefone e links de perfil são removidos antes do envio. **Limite:** nomes de pessoas escritos no texto podem passar, por isso a demo usa só dados fictícios.

**Quem é o responsável pelos dados (LGPD)?**
A universidade é a controladora, o Mentor é o operador e o provedor de IA é subprocessador. No piloto: maiores de 18 anos, termo de consentimento e coordenação ciente.

**O que o Google faz com os dados enviados?**
No plano gratuito do Gemini, o conteúdo pode ser usado para melhorar os produtos deles. Por isso a demo usa só dado fictício. Em produção seria necessário um plano com termos adequados, a ser verificado em contrato.

**Os documentos da disciplina ficam guardados?**
Não. O documento vira um mapa de tópicos na sessão e não é armazenado. Armazenamento e busca por vetores são um passo futuro, com regras de retenção definidas junto com a instituição.

**Como isso escala para uma universidade inteira?**
Hoje o professor envia o arquivo. Para escalar, a integração seria oficial, com o portal da instituição, e o mapa seria gerado uma vez por disciplina e reaproveitado pela turma. A arquitetura já separa essas peças.

**Funciona para qualquer curso?**
Foi testado com uma disciplina fictícia (Fundamentos Web). A rubrica de README é geral e o desafio muda por disciplina e semestre. Outros tipos de entrega, como código, são o próximo passo.

**Qual é o custo?**
Na demo, zero (plano gratuito). O custo por aluno ainda não foi medido: cada ciclo usa cerca de três chamadas ao modelo, e o sistema já registra tokens para calcular isso depois.

**Vocês usaram IA para construir isso?**
Sim, e está declarado no README: o projeto é desenvolvido com apoio do Claude (Anthropic). O estudo e a escrita do código foram acompanhados, e a transparência faz parte da proposta.

## Limites a declarar, sem esperar a pergunta

- Prompts calibrados só com material fictício.
- O sanitizador não pega nomes de pessoas.
- Sem leitura de PDF escaneado (sem OCR).
- Sem integração com o portal; o envio é manual.
- Interface provisória; o foco do MVP é o funcionamento do agente.
- Modo offline é uma simulação por regras simples, não uma avaliação.
