"""Provedor de demonstração: respostas determinísticas, sem rede e sem chave.

É o plano B da demonstração (internet ou API fora do ar). Ao contrário do
ProvedorFalso, que devolve um texto fixo por etapa, este lê o prompt e monta
uma resposta válida para ele: a rubrica do README muda conforme o desafio e o
nível, então uma resposta fixa não serviria.

Não é um modelo: o "julgamento" é por palavras-chave e serve só para mostrar o
fluxo funcionando. Nunca deve ser apresentado como avaliação de verdade.
"""

from __future__ import annotations

import json
import re

from mentor.application.portas import RequisicaoIA, RespostaIA

MODELO = "demonstracao-1"
MAXIMO_DE_TOPICOS = 6
TAMANHO_DO_TOPICO = 80

_MATERIAL = re.compile(r"<material>\n(.*)\n</material>", re.DOTALL)
_TOPICOS = re.compile(r"<topicos>\n(.*)\n</topicos>", re.DOTALL)
_README = re.compile(r"<readme>\n(.*)\n</readme>", re.DOTALL)
_NIVEL = re.compile(r"^Nível: (\w+)$", re.MULTILINE)
_CRITERIO = re.compile(r"^- \[([a-z0-9_]+)\] ", re.MULTILINE)
_PREFIXO_DE_LISTA = re.compile(r"^[\s\-\*\d\.\)]+")

PALAVRAS_POR_CRITERIO = {
    "titulo_e_descricao": ("#",),
    "como_instalar_e_rodar": ("instal", "rodar", "executar", "como usar", "abrir"),
    "exemplo_de_uso": ("exemplo", "captura", "screenshot", "imagem", "!["),
    "estrutura_do_projeto": ("estrutura", "pasta", "arquivos"),
    "creditos_e_equipe": ("autor", "autoria", "feito por", "equipe", "criado por"),
    "uso_de_ia": ("inteligência artificial", "uso de ia", "ferramentas de ia", "claude", "chatgpt", "gemini", "copilot"),
    "decisoes_de_design": ("decis", "escolhi", "optei"),
    "como_rodar_os_testes": ("pytest", "teste"),
    "limitacoes_e_proximos_passos": ("limita", "próximos passos"),
}

SUGESTAO_POR_CRITERIO = {
    "titulo_e_descricao": "Comece com um título e uma frase dizendo o que o projeto faz e para quem.",
    "como_instalar_e_rodar": "Explique, passo a passo, como outra pessoa abre ou executa o projeto.",
    "exemplo_de_uso": "Mostre o resultado: uma captura de tela ou um exemplo de uso ajuda quem lê.",
    "estrutura_do_projeto": "Descreva as pastas e os arquivos principais e para que serve cada um.",
    "creditos_e_equipe": "Diga quem fez o projeto e o papel de cada pessoa da equipe.",
    "uso_de_ia": "Conte com sinceridade se usou ferramentas de IA e em que parte do trabalho.",
    "decisoes_de_design": "Explique por que escolheu essa estrutura e o que descartou.",
    "como_rodar_os_testes": "Inclua o comando para rodar os testes e o resultado esperado.",
    "limitacoes_e_proximos_passos": "Liste o que ainda não funciona e o que pretende melhorar.",
}
SUGESTAO_GENERICA = "Mostre no README como este critério do desafio foi atendido."


def _topicos_do_material(material: str) -> list[str]:
    topicos: list[str] = []
    for linha in material.splitlines():
        limpa = _PREFIXO_DE_LISTA.sub("", linha).strip()[:TAMANHO_DO_TOPICO]
        if limpa and limpa not in topicos:
            topicos.append(limpa)
        if len(topicos) == MAXIMO_DE_TOPICOS:
            break
    return topicos or ["Conteúdo da disciplina"]


class ProvedorDeDemonstracao:
    def gerar(self, requisicao: RequisicaoIA) -> RespostaIA:
        etapas = {"ingestao": self._mapa, "gerador": self._desafio, "avaliador": self._avaliacao}
        if requisicao.etapa not in etapas:
            raise ValueError(f"Etapa desconhecida para a demonstração: {requisicao.etapa}")
        texto = json.dumps(etapas[requisicao.etapa](requisicao.prompt_usuario), ensure_ascii=False)
        return RespostaIA(
            texto=texto,
            modelo=MODELO,
            tokens_entrada=len(requisicao.prompt_sistema.split()) + len(requisicao.prompt_usuario.split()),
            tokens_saida=len(texto.split()),
        )

    @staticmethod
    def _mapa(prompt: str) -> dict:
        achado = _MATERIAL.search(prompt)
        return {"topicos": _topicos_do_material(achado.group(1) if achado else "")}

    @staticmethod
    def _desafio(prompt: str) -> dict:
        achado = _TOPICOS.search(prompt)
        topicos = [linha[2:] for linha in (achado.group(1).splitlines() if achado else []) if linha.startswith("- ")]
        topicos = topicos or ["Conteúdo da disciplina"]
        nivel = _NIVEL.search(prompt)
        return {
            "titulo": f"Projeto do mês: {topicos[0]}",
            "enunciado": (
                f"Crie um projeto que use o que a turma já estudou ({', '.join(topicos[:3])}). "
                f"Nível do desafio: {nivel.group(1) if nivel else 'guiado'}."
            ),
            "requisitos_obrigatorios": [
                "Usar os tópicos estudados em aula",
                "Publicar em um repositório no GitHub com README",
                "Escrever um texto curto para o LinkedIn contando o que aprendeu",
            ],
            "criterios_de_aceite": [
                "O projeto funciona ao ser aberto ou executado",
                "O README descreve o projeto e explica como rodá-lo",
            ],
            "desafios_extras": ["Adicionar um recurso que não foi pedido no enunciado"],
        }

    @staticmethod
    def _avaliacao(prompt: str) -> dict:
        achado = _README.search(prompt)
        readme = achado.group(1) if achado else ""
        texto = readme.casefold()
        itens = []
        for id_ in _CRITERIO.findall(prompt):
            if id_ in PALAVRAS_POR_CRITERIO:
                atendido = any(palavra in texto for palavra in PALAVRAS_POR_CRITERIO[id_])
                situacao = "presente" if atendido else "ausente"
            else:  # critérios do desafio: sem como checar por palavra-chave
                situacao = "presente" if len(readme) > 200 else "fraco"
            sugestao = "" if situacao == "presente" else SUGESTAO_POR_CRITERIO.get(id_, SUGESTAO_GENERICA)
            itens.append({"id": id_, "situacao": situacao, "sugestao": sugestao})
        return {"criterios": itens}
