"""Pre-reviewed, bounded, topic-specific narrative variations.

Each entry has four distinct (headline, support) frames for a carousel.
No external facts, statistics, invented cases, or attributions to real owners.
"""
from __future__ import annotations

TOPIC_SCRIPT = {
    "primeira-observacao": [
        ("A RUA DÁ PISTAS.", "Uma mudança merece atenção, mas ainda não é confirmação."),
        ("NÃO ANUNCIE UM SINAL.", "Observar um imóvel não significa saber que ele está disponível."),
        ("REGISTRE O CONTEXTO.", "Anote somente o que pôde observar diretamente."),
        ("CONFIRME ANTES DE AGIR.", "Uma conversa respeitosa esclarece mais do que uma suposição."),
    ],
    "portao-fechado": [
        ("LIMITE TAMBÉM INFORMA.", "Nem toda porta aberta à rua está aberta a uma abordagem."),
        ("INSISTIR PODE AFASTAR.", "Respeite a privacidade e o direito de não conversar."),
        ("OBSERVE SEM INVADIR.", "Não entre em propriedades nem registre dados pessoais sem base legítima."),
        ("RECUAR É UMA ESCOLHA.", "Profissionalismo também aparece quando você sabe encerrar."),
    ],
    "pergunta-invasiva": [
        ("A PERGUNTA TEM HORA.", "Nem toda informação precisa ser solicitada no primeiro contato."),
        ("INTIMIDADE NÃO É DADO.", "Evite perguntas pessoais que não são necessárias à captação."),
        ("CONVERSE COM RESPEITO.", "Explique seu papel e deixe espaço para uma resposta negativa."),
        ("CLAREZA ABRE DIÁLOGO.", "Apresente a finalidade antes de solicitar qualquer detalhe."),
    ],
    "rota-ineficiente": [
        ("TRAJETO NÃO É MÉTODO.", "Percorrer muitas ruas não prova produtividade."),
        ("TEMPO PRECISA DE CRITÉRIO.", "Organize prioridades sem inventar oportunidades no mapa."),
        ("REVEJA O PERCURSO.", "Registre o que foi feito e o que merece retorno legítimo."),
        ("MENOS VOLTAS SEM SENTIDO.", "Uma rota pensada ajuda a trabalhar com continuidade."),
    ],
    "promessa-preco": [
        ("PREÇO NÃO É PALPITE.", "Uma conversa inicial não substitui avaliação responsável."),
        ("ESTIMATIVA EXIGE BASE.", "Não transforme desejo do proprietário em valor comprovado."),
        ("SEPARE DADO E HIPÓTESE.", "Encaminhe as informações verificadas ao profissional responsável."),
        ("NÃO PROMETA RESULTADO.", "Negociação e avaliação pertencem ao trabalho habilitado."),
    ],
    "silencio-proprietario": [
        ("SILÊNCIO NÃO É SIM.", "Uma ausência de resposta não autoriza insistência."),
        ("PARE DE ADIVINHAR.", "O motivo da falta de retorno pode ser desconhecido."),
        ("REGISTRE SEM PRESSIONAR.", "Anote o contato e respeite preferências informadas."),
        ("RESPEITE O INTERVALO.", "Um retorno exige contexto, propósito e consentimento."),
    ],
    "caderno-desorganizado": [
        ("ANOTAR É SÓ O COMEÇO.", "Um dado perdido dificilmente ajuda no próximo contato."),
        ("INFORMAÇÃO SOLTA CONFUNDE.", "Registros sem data e contexto podem ficar obsoletos."),
        ("PADRONIZE O ESSENCIAL.", "Separe origem, data e pendências sem acumular dados desnecessários."),
        ("ENCONTRE O QUE IMPORTA.", "Organização melhora o repasse de informações verificadas."),
    ],
    "dados-sem-verificar": [
        ("UM NÚMERO ERRADO PESA.", "Metragem e documentação precisam ter fonte confiável."),
        ("PARE ANTES DE DIVULGAR.", "Uma informação não confirmada não deve virar anúncio."),
        ("REGISTRE A ORIGEM.", "Identifique quem informou e o que ainda exige conferência."),
        ("SÓ CONFIRME O CONFIRMADO.", "Transparência é melhor do que precisão inventada."),
    ],
    "retorno-sem-contexto": [
        ("RETOMAR EXIGE MEMÓRIA.", "Uma conversa anterior contém informações que precisam de contexto."),
        ("NÃO REPITA NO AUTOMÁTICO.", "Perguntas já respondidas podem tornar o contato cansativo."),
        ("CONSULTE O HISTÓRICO.", "Antes de falar, revise o que foi informado legitimamente."),
        ("CONTINUIDADE É CUIDADO.", "Uma mensagem objetiva respeita o tempo de quem responde."),
    ],
    "risco-exposicao": [
        ("DISCRIÇÃO TAMBÉM CONTA.", "Dados de terceiros não são material para divulgação livre."),
        ("ENDEREÇO NÃO É ISCA.", "Evite expor rotina, contato ou detalhes pessoais sem necessidade."),
        ("CONTROLE O REGISTRO.", "Guarde apenas dados pertinentes e proteja o acesso."),
        ("RESPEITO GERA CONFIANÇA.", "Privacidade faz parte de uma abordagem profissional."),
    ],
    "recusa-clara": [
        ("NÃO É NÃO.", "Uma negativa expressa deve ser respeitada sem insistência."),
        ("INSISTÊNCIA NÃO CONVERTE.", "Pressionar não transforma uma recusa em oportunidade."),
        ("ENCERRE COM EDUCAÇÃO.", "Agradeça e registre somente o necessário."),
        ("RESPEITAR TAMBÉM É AGIR.", "A maturidade aparece quando você sabe recuar."),
    ],
    "parceria-corretor": [
        ("CADA FUNÇÃO TEM LIMITE.", "Captação e intermediação exigem papéis bem definidos."),
        ("SEM PROMESSA INDEVIDA.", "Não apresente negociação como responsabilidade do captador."),
        ("ENCAMINHE FATOS.", "Registre o que foi informado e o que ainda depende de confirmação."),
        ("PARCERIA COM CLAREZA.", "O corretor responsável conduz as atividades que lhe cabem."),
    ],
    "foto-sem-consentimento": [
        ("FOTOGRAFAR NÃO É DIREITO.", "Um imóvel de terceiro pede cuidado e autorização."),
        ("PRIVACIDADE VEM ANTES.", "Evite registros de moradores, documentos e interiores sem permissão."),
        ("PEÇA AUTORIZAÇÃO.", "Explique o propósito antes de registrar ou compartilhar."),
        ("PUBLICAR EXIGE CUIDADO.", "Nem toda imagem obtida deve ir para divulgação."),
    ],
    "sinal-sem-prova": [
        ("A FACHADA NÃO RESPONDE.", "Um espaço aparentemente vazio não confirma disponibilidade."),
        ("A APARÊNCIA ENGANA.", "Movimento, silêncio e placa não bastam para afirmar venda."),
        ("FAÇA A DISTINÇÃO.", "Separe observação externa de informação fornecida."),
        ("INVESTIGUE COM RESPEITO.", "Somente confirmação legítima autoriza divulgar uma oportunidade."),
    ],
    "placa-desatualizada": [
        ("UMA PLACA TEM DATA.", "Um anúncio visível pode não refletir a situação atual."),
        ("NÃO PRESUMA ESTOQUE.", "A disponibilidade precisa ser confirmada antes de ofertar."),
        ("VERIFIQUE A ORIGEM.", "Busque o contato adequado e respeite o momento."),
        ("ATUALIZAÇÃO É TRABALHO.", "Registro antigo não substitui informação atual."),
    ],
    "checklist-extenso": [
        ("NÃO FAÇA INTERROGATÓRIO.", "Muitas perguntas de uma vez podem atrapalhar o diálogo."),
        ("PRIORIZE O NECESSÁRIO.", "Nem todo detalhe é indispensável ao primeiro registro."),
        ("ESCUTE ANTES DE MARCAR.", "Organize dados essenciais sem pressionar o proprietário."),
        ("CHECKLIST DEVE AJUDAR.", "Uma estrutura simples pode preservar o contexto."),
    ],
    "horario-abordagem": [
        ("A HORA DIZ MUITO.", "Disponibilidade não deve ser presumida pela presença de alguém."),
        ("EVITE SURPRESAS.", "Uma abordagem inesperada pode ser inconveniente."),
        ("RESPEITE O MOMENTO.", "Apresente-se com clareza e aceite que a resposta pode ser não."),
        ("TEMPO É DO OUTRO.", "Escolher quando não insistir também faz parte do método."),
    ],
    "lead-nao-qualificado": [
        ("CURIOSIDADE NÃO É INTENÇÃO.", "Interesse inicial não comprova uma decisão de venda."),
        ("NÃO FORCE UM SINAL.", "Perguntas devem esclarecer, não conduzir a resposta."),
        ("REGISTRE A RESPOSTA.", "Guarde apenas o que foi realmente informado."),
        ("QUALIFICAÇÃO COM TATO.", "Contexto ajuda a encaminhar o contato corretamente."),
    ],
    "preparo-documental": [
        ("PREPARE-SE PARA O CONTATO.", "Informação incompleta aumenta o risco de erro."),
        ("DOCUMENTO NÃO É PRESSA.", "Não solicite material sensível sem necessidade legítima."),
        ("SAIBA O QUE CONFIRMAR.", "Registre pendências com a fonte correspondente."),
        ("TRANSPARÊNCIA AJUDA.", "O que falta conferir deve permanecer como pendente."),
    ],
    "observacao-e-fato": [
        ("VER NÃO É SABER TUDO.", "Observação externa tem limites."),
        ("RELATO NÃO É PROVA.", "Informação de terceiros precisa ser tratada como relato."),
        ("CRIE TRÊS CAMPOS.", "Registre o visto, o informado e o confirmado."),
        ("CLAREZA ANTES DO ENVIO.", "Distinguir fontes diminui afirmações precipitadas."),
    ],
    "descricao-generalista": [
        ("GENÉRICO NÃO EXPLICA.", "Uma ficha vaga não descreve características verificadas."),
        ("ADJETIVO NÃO É DETALHE.", "Evite preencher lacunas com frases prontas."),
        ("DESCREVA O QUE EXISTE.", "Use informações observadas ou confirmadas pela fonte correta."),
        ("ESPECIFICIDADE COM CUIDADO.", "Melhor um dado ausente do que uma invenção."),
    ],
    "processo-sem-notas": [
        ("MEMÓRIA NÃO É SISTEMA.", "Acompanhar contatos pede registros simples e claros."),
        ("NÃO DEIXE SEM CONTEXTO.", "Datas e motivos ajudam a lembrar o que foi combinado."),
        ("ANOTE APENAS O ÚTIL.", "Preserve a finalidade e a privacidade de cada registro."),
        ("RETOME COM PROPÓSITO.", "O histórico serve para evitar repetição e confusão."),
    ],
    "expectativa-irreal": [
        ("PROMESSA NÃO É PLANO.", "Um resultado depende de fatores fora do controle do captador."),
        ("CUIDADO COM CERTEZAS.", "Evite garantir venda, preço ou prazo."),
        ("EXPLIQUE OS LIMITES.", "Deixe claro o que foi confirmado e quem conduz cada etapa."),
        ("CONFIANÇA SEM EXAGERO.", "Uma comunicação responsável fortalece a relação."),
    ],
    "reabordagem": [
        ("RETORNO TEM CONTEXTO.", "A insistência automática pode desgastar a relação."),
        ("NÃO CONFUNDA PERSISTÊNCIA.", "Contato repetido não é necessariamente contato útil."),
        ("REVISE A ÚLTIMA CONVERSA.", "Respeite negativas e preferências registradas."),
        ("VOLTE COM UM MOTIVO.", "Cada nova abordagem precisa ser legítima e clara."),
    ],
}


def topic_frames(topic_id: str) -> list[tuple[str, str]]:
    if topic_id not in TOPIC_SCRIPT:
        raise ValueError("Tema sem progressão editorial aprovada.")
    return TOPIC_SCRIPT[topic_id]
