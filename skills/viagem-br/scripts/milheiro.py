#!/usr/bin/env python3
"""Milheiro da emissão: (preço cash − taxas) ÷ milhas × 1000, contra a sua régua.

A régua vem de dois lugares, programa por programa:

  ~/.viagem-br/regua-milheiro.md   os valores que você gravou. Fica fora da pasta da skill,
                                   então atualizar a skill não mexe neles.
  references/regua-milheiro.md     as médias de referência que vêm no pacote. Valem para o
                                   programa que você não gravou e saem marcadas
                                   [MÉDIA DE REFERÊNCIA].

Programa sem valor em nenhum dos dois: calcula o milheiro e marca [FALTA: valor da sua régua].
O script lê os arquivos a cada execução e não guarda valor nenhum.

Trava de atualidade: passados 90 dias da data do valor (a sua, pros seus; a do pacote,
pras médias), ou sem data nenhuma, a comparação sai marcada com [RECONFIRMAR].

Com --estimar, só diz quanto as milhas ficam em reais, mais ou menos, pelo preço de
referência (o seu, se gravou; senão a média). Programa sem valor marca
[FALTA: seu preço de referência]. É estimativa e não muda o veredito.

Com --equilibrio, pra emissão que veio sem número (o seats.aero escondeu o preço, não
acompanha a rota ou não cobre o programa), diz até quantos pontos ela ainda passa da régua:
(preço cash − taxas) ÷ valor da régua × 1.000. É o que você compara com o site do programa.
Com --pax, preço e taxas são do grupo inteiro e o limite sai por pessoa e no total.

Em viagem de ida e volta, o lado do dinheiro é o que a emissão evita, e não o só-ida do
sentido: emitir um sentido obriga a comprar o outro em só-ida, e isso pode custar mais que
o bilhete único. No lugar de --cash entram os três preços em dinheiro (--ida-e-volta,
--so-ida e --so-volta) e o que a emissão cobre (--sentido ida, volta ou os-dois). O script
acha a compra mais barata e desconta o sentido que continua em dinheiro. Com --equilibrio e
sem --sentido, devolve os três limites de uma vez.

Com --banco, pra quem tem os pontos no banco (Livelo, Esfera...): diz quantos pontos transferir
pra cobrir as milhas da emissão, pela proporção que você informar (--proporcao 3 = 3 pontos por
milha; o base_ratio do seats.aero, que vem ao contrário e abaixo de 1, também serve), e se cabe
no --saldo. Com --cash e --taxas, diz quanto cada 1.000 pontos do banco rendem na emissão,
contra o que eles custam pra repor. Aí --milhas é o total do grupo, como --cash e --taxas.
Emissão que pede menos que o mínimo de transferência gasta o mínimo: ele sai da tabela de
references/fatos-programas.md, e --minimo troca pelo que o app do banco mostrar.
Milheiro bom na régua do programa pode ser troca ruim pra quem paga 3 pontos por milha. Com
--equilibrio, --banco troca a régua do programa pelo custo do ponto do banco. Programa igual ao
banco é passagem da loja dele, sem transferência.

Com --gravar, guarda um valor seu: `regua` é o máximo que você aceita pagar por 1.000
milhas; `preco` é o que você costuma pagar.

A taxa sai do lado do dinheiro: o preço cash no Brasil já vem com a taxa de embarque
embutida. Preço, taxas e milhas entram na mesma base de passageiros: o Google devolve
o total do grupo; o seats.aero, milhas e taxa por pessoa.

Exemplos:
  milheiro.py --cash 5546 --taxas 0 --milhas 50000 --programa azul
  milheiro.py --cash "R$ 5.546,50" --taxas 2913 --milhas 50000 --programa "miles&more"
  milheiro.py --cash 5546 --taxas 2913 --milhas "50.000" --programa AZUL
  milheiro.py --estimar --milhas 70000 --taxas 245 --programa smiles
  milheiro.py --gravar regua smiles 20,50
  milheiro.py --gravar regua smiles 20,50 --gravar preco smiles 18
  milheiro.py --cash 2173 --taxas desconhecida --milhas 96000 --programa smiles
  milheiro.py --cambio USD
  milheiro.py --equilibrio --cash 4264 --taxas 288 --programa azul
  milheiro.py --equilibrio --cash 8529 --taxas desconhecida --programa azul --pax 2
  milheiro.py --ida-e-volta 11699 --so-ida 7595 --so-volta 5781 --sentido ida --milhas 390000 --taxas 576 --programa azul
  milheiro.py --equilibrio --ida-e-volta 11699 --so-ida 7595 --so-volta 5781 --taxas desconhecida --programa azul --pax 2
  milheiro.py --banco Livelo --proporcao 3 --milhas 18000 --programa qatar --saldo 60000
  milheiro.py --banco Esfera --proporcao 0.5 --milhas 20000 --programa iberia --cash 2300 --taxas 310
  milheiro.py --banco Livelo --proporcao 1 --milhas 6000 --programa smiles --saldo 8000 --minimo 1000
  milheiro.py --equilibrio --banco Livelo --proporcao 1 --saldo 60000 --cash 1846 --taxas desconhecida --programa latam --pax 2
"""
import argparse
import json
import math
import re
import unicodedata
import urllib.error
import urllib.request
from collections import namedtuple
from datetime import date, timedelta
from functools import partial
from pathlib import Path

ARQUIVO_REGUA = Path(__file__).resolve().parent.parent / "references" / "regua-milheiro.md"
ARQUIVO_FATOS = ARQUIVO_REGUA.with_name("fatos-programas.md")  # a tabela de mínimos por transferência
# A régua da pessoa mora fora da pasta da skill: atualizar a skill não mexe nela.
PASTA_DO_USUARIO = Path.home() / ".viagem-br"
ARQUIVO_USUARIO = PASTA_DO_USUARIO / "regua-milheiro.md"
FALTA_REGUA = "[FALTA: valor da sua régua]"
FALTA_PRECO = "[FALTA: seu preço de referência]"
VALIDADE_DIAS = 90

_TABELA_RE = r"<!-- {nome}:inicio -->(.*?)<!-- {nome}:fim -->"
_ROTULO_DA_DATA = "Última atualização da régua (DD/MM/AAAA):"
_DATA_RE = re.compile(r"^" + re.escape(_ROTULO_DA_DATA) + r"[ \t]*(\S*)", re.MULTILINE)
_MEDIA_RE = re.compile(r"\(\s*m[eé]dia\s*\)", re.IGNORECASE)
AVISO_MEDIA = ("[MÉDIA DE REFERÊNCIA: não é o seu custo; grave o seu valor com "
               "--gravar {} <valor>.]")
TABELAS = {"regua": "valor máximo da sua régua", "preco": "seu preço de referência"}
TAXA_DESCONHECIDA = "desconhecida"
SENTIDOS = ("ida", "volta", "os-dois")
ROTULOS_DO_SENTIDO = {"ida": "só a ida em pontos", "volta": "só a volta em pontos",
                      "os-dois": "ida e volta em pontos"}
MINIMO_DO_APP = "Se o app mostrar mínimo menor (clube ou parte em dinheiro), refaça com --minimo."
MINIMO_NAO_CONFERIDO = ("[MÍNIMO NÃO CONFERIDO: a tabela de references/fatos-programas.md não traz mínimo de {} pra {}. "
                        "Veja no app do banco se essa transferência existe e refaça com --minimo.]")
AVISO_TAXA = ("[TAXA DESCONHECIDA: calculado com taxa zero, então o milheiro real é menor que esse. "
              "Confira a taxa no checkout do programa.]")
AVISO_TAXA_EQUILIBRIO = ("[TAXA DESCONHECIDA: calculado com taxa zero, então o limite real é menor que esse. "
                         "Confira a taxa no checkout do programa.]")
PTAX_URL = ("https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
            "CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
            "?@moeda='{moeda}'&@dataInicial='{inicio}'&@dataFinalCotacao='{fim}'&$format=json"
            "&$select=cotacaoVenda,dataHoraCotacao&$filter=tipoBoletim%20eq%20'Fechamento'"
            "&$orderby=dataHoraCotacao%20desc&$top=1")

MODELO_DO_USUARIO = """# Minha régua do milheiro (Viagem BR)

Seus valores, em R$ por 1.000 milhas. Este arquivo fica fora da pasta da skill: atualizar a skill não mexe nele.

Programa que não estiver aqui usa a média de referência que vem na skill. Pra voltar à média, apague a linha do programa.

Pra gravar, diga pro Claude "preenche minha régua". Ou edite as tabelas aqui: aceita `20`, `20,50` ou `R$ 20,50`.

## Sua régua

O valor máximo que você aceita pagar por 1.000 milhas de cada programa.

<!-- regua:inicio -->
| Programa | Valor máximo (R$ por 1.000) |
|---|---|
<!-- regua:fim -->

Última atualização da régua (DD/MM/AAAA):

Passados 90 dias dessa data, o resultado pede pra reconfirmar os valores.

## Seu preço de referência

O que você costuma pagar por 1.000 milhas. Serve só pra estimar quanto a emissão fica em reais.

<!-- preco:inicio -->
| Programa | Preço de referência (R$ por 1.000) |
|---|---|
<!-- preco:fim -->
"""

# valores: chave do programa → R$ por 1.000 (só o que está preenchido)
# atualizada_em: date ou None. Com as duas camadas, é a data das médias do pacote
# medias: chaves cujo valor ainda é a média de referência que veio no pacote
# datas: chave → date dos valores que a pessoa gravou (vale no lugar de atualizada_em)
Regua = namedtuple("Regua", "valores atualizada_em medias datas", defaults=(frozenset(), None))

# Custo de 1.000 milhas ou pontos na comparação: R$, de onde veio, os avisos que vão junto e em que
# unidade sai o limite. `minimo`: milhas que a menor transferência do banco dá
Custo = namedtuple("Custo", "valor origem avisos unidade minimo", defaults=("pontos", 0))

# nomes de exibição → chave da régua (mapa explícito, sem adivinhação:
# normalizar "LATAM Pass"→latam regra por regra criaria falsos positivos)
NOMES_DE_EXIBICAO = {
    "miles & go": "miles_go",
    "latam pass": "latam",
    "flying blue": "flying_blue",
    # códigos que o seats.aero devolve em mileage_program
    "flyingblue": "flying_blue",
    "copa": "connectmiles",
    "iberia": "avios",
    "british": "avios",
    "qatar": "avios",
    "finnair": "avios",
    "tap": "miles_go",
    "aa": "american",
    "aadvantage": "american",
    "emirates": "skywards",
}

# ecos de ambiguidade do parse (impressos pelo main antes do resultado)
ECOS: list[str] = []


def reais_br(x: float) -> str:
    """110.93 → '110,93'; 1234.5 → '1.234,50'; -10 → '-10,00'."""
    sinal = "-" if x < 0 else ""
    inteiro, frac = f"{abs(x):.2f}".split(".")
    grupos = []
    while len(inteiro) > 3:
        grupos.insert(0, inteiro[-3:])
        inteiro = inteiro[:-3]
    return sinal + ".".join([inteiro, *grupos]) + f",{frac}"


def numero_br(txt: str, eco_milhar: bool = False) -> float:
    """"R$ 1.234,56" → 1234.56. Vírgula é decimal e ponto é milhar quando há
    vírgula; sem vírgula, ponto seguido de exatamente 3 dígitos é milhar
    ("120.000" → 120000), o resto é decimal ("5546.5" → 5546.5). O ramo
    ambíguo do milhar registra eco quando eco_milhar (dinheiro)."""
    limpo = re.sub(r"[\s ]", "", txt.replace("R$", "").replace("r$", ""))
    if limpo.startswith("-"):
        raise argparse.ArgumentTypeError(
            f"valor negativo não faz sentido aqui: {txt!r}")
    if "," in limpo:
        inteiro, _, frac = limpo.partition(",")
        numero = f"{inteiro.replace('.', '')}.{frac.replace('.', '')}"
        numero = numero.rstrip(".")
    elif re.fullmatch(r"\d+\.\d{3}", limpo):
        numero = limpo.replace(".", "")
        if eco_milhar:
            ECOS.append(f"interpretado {txt.strip()!r} como {numero} (milhar): "
                        "se era decimal, use vírgula")
    else:
        numero = limpo
    try:
        valor = float(numero)
    except ValueError:
        valor = math.nan
    if not math.isfinite(valor):
        raise argparse.ArgumentTypeError(
            f"não entendi o valor (use R$ 1.234,56 ou 1234.56): {txt!r}")
    return valor


def _sem_acento(txt: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", txt) if not unicodedata.combining(c))


def chave_programa(programa: str) -> str:
    """"AZUL"/" Smiles " → chave em minúsculas e sem acento; "LATAM Pass" etc. pelo mapa."""
    nome = _sem_acento(programa).strip().casefold()
    return NOMES_DE_EXIBICAO.get(nome, nome)


def proporcao_br(txt: str) -> float:
    """Pontos do banco por 1 milha do programa.

    "3" e "3,5" são o que o app do banco mostra (3 pontos viram 1 milha). Valor abaixo de 1 é o
    `base_ratio` do seats.aero, que diz quantas milhas cada ponto vira: 0,3333 → 3."""
    try:
        valor = float(txt.strip().replace(",", "."))
    except ValueError:
        valor = 0.0
    if not 0.01 <= valor <= 100:
        raise argparse.ArgumentTypeError(
            f"não entendi a proporção {txt!r}: use os pontos do banco por milha (3 ou 3,5) "
            "ou o base_ratio do seats.aero (0.3333)")
    return valor if valor >= 1 else round(1 / valor, 2)


def bonus_br(txt: str) -> float:
    """Bônus em percentual, com ou sem o sinal: 30 ou 30%."""
    return numero_br(txt.strip().rstrip("% "))


def _data_br(txt: str):
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", txt.strip())
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def _celulas(linha: str):
    """Células de uma linha de dado da tabela; None para cabeçalho, traço e texto solto."""
    linha = linha.strip()
    if not linha.startswith("|"):
        return None
    celulas = [c.strip() for c in linha.strip("|").split("|")]
    if len(celulas) < 2 or celulas[0].casefold() == "programa" or not celulas[0].strip("-: "):
        return None
    return celulas


def _bloco(texto: str, nome: str):
    return re.search(_TABELA_RE.format(nome=nome), texto, re.DOTALL)


def _linhas_da_tabela(texto: str, nome: str) -> list:
    """Linhas de dado de uma tabela delimitada por comentários: [(programa, valor em texto)]."""
    bloco = _bloco(texto, nome)
    todas = (_celulas(linha) for linha in (bloco.group(1) if bloco else "").splitlines())
    return [(c[0], c[1]) for c in todas if c]


def _ler_tabela(texto: str, nome: str):
    """Lê uma tabela delimitada por comentários: (valores, medias).

    Valor em branco, zero ou ilegível não entra. Valor seguido de "(média)" é a média
    de referência que veio no pacote: entra nos valores e a chave vai pra `medias`."""
    valores, medias = {}, set()
    for programa, celula in _linhas_da_tabela(texto, nome):
        bruto, marcas = _MEDIA_RE.subn("", celula)
        if not bruto.strip():
            continue
        try:
            valor = numero_br(bruto)
        except argparse.ArgumentTypeError:
            ECOS.append(f"não entendi o valor de {programa} na régua: {celula!r}")
            continue
        if valor > 0:
            chave = chave_programa(programa)
            valores[chave] = valor
            if marcas:
                medias.add(chave)
    return valores, frozenset(medias)


def interpretar_regua(texto: str) -> Regua:
    """Lê a tabela da régua e a data da última atualização de um texto só."""
    data = _DATA_RE.search(texto)
    valores, medias = _ler_tabela(texto, "regua")
    return Regua(valores, _data_br(data.group(1)) if data else None, medias)


def _texto(caminho: Path, avisar: bool = True) -> str:
    try:
        return caminho.read_text(encoding="utf-8")
    except OSError:
        if avisar:
            ECOS.append(f"não achei a régua em {caminho.name}")
        return ""


def _da_pessoa(nome: str):
    """(valores, data) que a pessoa gravou no arquivo dela, que pode não existir.

    Linha com "(média)" não é dela: quem copiou a tabela do pacote inteira não
    transforma as médias em régua própria."""
    texto = _texto(ARQUIVO_USUARIO, avisar=False)
    valores, medias = _ler_tabela(texto, nome)
    data = _DATA_RE.search(texto)
    return ({k: v for k, v in valores.items() if k not in medias},
            _data_br(data.group(1)) if data else None)


def ler_regua(caminho: Path = None) -> Regua:
    """As médias do pacote e, por cima, programa por programa, o que a pessoa gravou."""
    pacote = interpretar_regua(_texto(caminho or ARQUIVO_REGUA))
    dela, data = _da_pessoa("regua")
    if not dela:
        return pacote
    return Regua({**pacote.valores, **dela}, pacote.atualizada_em,
                 pacote.medias - set(dela), dict.fromkeys(dela, data))


def _precos(caminho: Path = None):
    """(preços, medias): os do pacote e, por cima, os que a pessoa gravou."""
    precos, medias = _ler_tabela(_texto(caminho or ARQUIVO_REGUA), "preco")
    dela, _ = _da_pessoa("preco")
    return {**precos, **dela}, medias - set(dela)


def ler_precos(caminho: Path = None) -> dict:
    """Preço de referência por programa."""
    return _precos(caminho)[0]


def taxa_br(txt: str):
    """Taxa em reais, ou "desconhecida" quando o cache não informa ("?" também vale)."""
    if txt.strip().casefold() in (TAXA_DESCONHECIDA, "?"):
        return TAXA_DESCONHECIDA
    return numero_br(txt, eco_milhar=True)


def cambio(moeda: str, hoje=None) -> str:
    """Última cotação PTAX de venda do Banco Central. Só manda o código da moeda e as datas.

    A janela volta 7 dias porque fim de semana e feriado não têm boletim."""
    codigo = moeda.strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", codigo):
        raise ValueError(f"código de moeda inválido: {moeda!r} (use, por exemplo, USD, EUR ou CAD)")
    fim = hoje or date.today()
    url = PTAX_URL.format(moeda=codigo, inicio=f"{fim - timedelta(days=7):%m-%d-%Y}", fim=f"{fim:%m-%d-%Y}")
    pedido = urllib.request.Request(url, headers={"User-Agent": "viagem-br/1"})
    falta = (f"[FALTA: câmbio de {codigo}] O Banco Central não devolveu cotação agora. Sem câmbio, "
             "não calcule o milheiro de taxa cobrada nessa moeda.")
    try:
        with urllib.request.urlopen(pedido, timeout=20) as resposta:
            valores = json.loads(resposta.read().decode("utf-8")).get("value") or []
    except (urllib.error.URLError, OSError, ValueError):
        return falta
    if not valores:
        return falta
    valor = f"{valores[0]['cotacaoVenda']:.4f}".replace(".", ",")
    quando = date.fromisoformat(valores[0]["dataHoraCotacao"][:10])
    return f"{codigo}: R$ {valor} (PTAX de venda do Banco Central, fechamento de {quando:%d/%m/%Y})"


def milheiro(preco_cash: float, taxas: float, milhas: int) -> float:
    return (preco_cash - taxas) / milhas * 1000


def estimar(milhas: float, programa: str, taxas: float = None, precos: dict = None,
            medias=None) -> str:
    """Quanto a emissão fica em reais, mais ou menos, pelo preço de referência.

    `medias`: chaves cujo preço ainda é a média que veio no pacote."""
    if precos is None:
        precos, medias = _precos()
    nome = programa.strip()
    chave = chave_programa(programa)
    if chave not in precos:
        return (f"{nome}: {FALTA_PRECO} Pergunte quanto a pessoa costuma pagar e grave com "
                f"--gravar preco \"{nome}\" <valor>.")
    preco = precos[chave]
    pontos = milhas / 1000 * preco
    origem = ("estimativa pela média de referência, não pelo seu preço"
              if chave in (medias or ()) else "estimativa")
    base = (f"{nome}: as milhas ficam mais ou menos R$ {reais_br(pontos)} "
            f"(R$ {reais_br(preco)} o milheiro, {origem})")
    if taxas is None:
        return base + " [FALTA: taxas]"
    return (base + f"; com R$ {reais_br(taxas)} de taxas, mais ou menos "
            f"R$ {reais_br(pontos + taxas)} no total.")


def gravar(tabela: str, programa: str, valor: float, hoje=None) -> str:
    """Grava um valor da pessoa no arquivo dela, fora da pasta da skill, e devolve a confirmação.

    `regua` é o máximo que ela aceita pagar por 1.000 milhas e renova a data da régua;
    `preco` é o que ela costuma pagar. Cria o arquivo e a pasta se não existirem."""
    if tabela not in TABELAS:
        raise ValueError(f"tabela desconhecida: {tabela!r} (use regua ou preco)")
    if not valor > 0:
        raise ValueError("o valor precisa ser maior que zero. Pra voltar à média, apague a "
                         f"linha do programa em {ARQUIVO_USUARIO}")
    nome = programa.strip()
    chave = chave_programa(nome)
    texto = _texto(ARQUIVO_USUARIO, avisar=False) or MODELO_DO_USUARIO
    bloco = _bloco(texto, tabela)
    if bloco is None:
        raise ValueError(f"{ARQUIVO_USUARIO} está sem os marcadores da tabela '{tabela}'. "
                         "Guarde uma cópia, apague o arquivo e grave de novo.")
    linhas, gravada = [], False
    for linha in bloco.group(1).strip("\n").splitlines():
        celulas = _celulas(linha)
        if celulas and chave_programa(celulas[0]) == chave:
            if not gravada:
                nome = celulas[0]  # mantém o nome que já estava na linha
                linhas.append(f"| {nome} | {reais_br(valor)} |")
            gravada = True
        else:
            linhas.append(linha)
    if not gravada:
        linhas.append(f"| {nome} | {reais_br(valor)} |")
    novo = texto[:bloco.start(1)] + "\n" + "\n".join(linhas) + "\n" + texto[bloco.end(1):]
    if tabela == "regua":
        data = f"{_ROTULO_DA_DATA} {(hoje or date.today()):%d/%m/%Y}"
        novo, trocas = _DATA_RE.subn(data, novo, count=1)
        if not trocas:
            novo = novo.rstrip("\n") + f"\n\n{data}\n"
    ARQUIVO_USUARIO.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO_USUARIO.write_text(novo, encoding="utf-8")

    confirmacao = (f"Gravado em {ARQUIVO_USUARIO}: {nome}, R$ {reais_br(valor)} por 1.000 milhas ou pontos "
                   f"({TABELAS[tabela]}). Atualizar a skill não mexe nesse arquivo.")
    pacote = _texto(ARQUIVO_REGUA, avisar=False)
    conhecidos = {chave_programa(p) for t in TABELAS for p, _ in _linhas_da_tabela(pacote, t)}
    if chave not in conhecidos:
        confirmacao += (f" '{nome}' não está nas tabelas do pacote: confira o nome. "
                        "Vale o código que o seats.aero usa, como united ou turkish.")
    return confirmacao


def _aviso_validade(regua: Regua, chave: str, hoje=None) -> str:
    """Trava de atualidade: sem data ou vencido, o resultado sai marcado.

    Valor que a pessoa gravou segue a data dela; média segue a data do pacote."""
    dela = regua.datas is not None and chave in regua.datas
    data = regua.datas[chave] if dela else regua.atualizada_em
    if chave in regua.medias:
        if data is None:
            return " [RECONFIRMAR: as médias de referência estão sem data.]"
        if ((hoje or date.today()) - data).days <= VALIDADE_DIAS:
            return ""
        return (f" [RECONFIRMAR: as médias de referência são de {data:%d/%m/%Y}, mais de "
                f"{VALIDADE_DIAS} dias atrás; veja se há versão nova da skill.]")
    if data is None:
        return (" [RECONFIRMAR: sua régua está sem data de atualização; "
                "confirme se o valor ainda vale.]")
    if ((hoje or date.today()) - data).days <= VALIDADE_DIAS:
        return ""
    return (f" [RECONFIRMAR: sua régua é de {data:%d/%m/%Y}, mais de "
            f"{VALIDADE_DIAS} dias atrás; confirme se o valor ainda vale.]")


def comparar(milheiro_calc: float, programa: str, regua: Regua = None, hoje=None) -> str:
    if milheiro_calc <= 0:
        return (f"R$ {reais_br(milheiro_calc)}/milheiro: as taxas igualam ou passam o preço "
                "em dinheiro. Pagar em dinheiro, as milhas não geram valor nesta emissão.")
    regua = ler_regua() if regua is None else regua
    chave = chave_programa(programa)
    nome = programa.strip()
    if chave not in regua.valores:
        return (f"R$ {reais_br(milheiro_calc)}/milheiro: {FALTA_REGUA} Sem esse valor para "
                f"{nome}, a decisão de comprar pontos fica pendente. Pergunte o valor e grave "
                f"com --gravar regua \"{nome}\" <valor>.")
    valor = regua.valores[chave]
    dif = round(milheiro_calc - valor, 2)
    pos = "igual" if dif == 0 else ("abaixo" if dif < 0 else "acima")
    if chave in regua.medias:
        ref = ("igual à" if dif == 0 else f"{pos} da") + " média de referência"
        aviso = " " + AVISO_MEDIA.format("regua <programa>")
    else:
        ref = ("igual ao" if dif == 0 else f"{pos} do") + " valor da sua régua"
        aviso = ""
    return (f"R$ {reais_br(milheiro_calc)}/milheiro: {ref} para {nome} "
            f"(R$ {reais_br(valor)}), diferença de R$ {reais_br(abs(dif))} por milheiro."
            f"{aviso}{_aviso_validade(regua, chave, hoje)}")


def pontos_de_equilibrio(preco_cash: float, taxas: float, valor_regua: float, pax: int = 1) -> int:
    """Até quantos pontos a emissão ainda passa da régua.

    É a conta do milheiro virada: (preço cash − taxas) ÷ valor da régua × 1.000.
    Abaixo desse número o milheiro fica acima da régua; nele ou acima, não.
    Com `pax`, preço e taxas são do grupo e o número sai por pessoa."""
    return math.floor(round((preco_cash - taxas) / valor_regua * 1000 / pax, 6))


def _milhar_br(n: int) -> str:
    return reais_br(n).split(",")[0]


def _custo_do_programa(programa: str, regua: Regua = None, hoje=None, gravar_como: str = "regua <programa>"):
    """O custo pela régua do programa que emite, ou None sem valor da pessoa nem média."""
    regua = ler_regua() if regua is None else regua
    chave = chave_programa(programa)
    if chave not in regua.valores:
        return None
    if chave in regua.medias:
        origem, avisos = "da média de referência", " " + AVISO_MEDIA.format(gravar_como)
    else:
        origem, avisos = "do valor da sua régua", ""
    return Custo(regua.valores[chave], origem, avisos + _aviso_validade(regua, chave, hoje))


def _abaixo_do_minimo(pontos: int, custo: Custo) -> str:
    """Limite que não passa do que a menor transferência dá: a diferença fica parada no programa."""
    if not custo.minimo or pontos > custo.minimo:
        return ""
    return (f" (não chega às {_milhar_br(custo.minimo)} do mínimo de transferência: só compensa pra quem já tem "
            "uso pras que sobrarem)")


def equilibrio(preco_cash: float, taxas: float, programa: str, regua: Regua = None, hoje=None,
               pax: int = 1, custo: Custo = None) -> str:
    """Pra emissão sem número (preço escondido, rota não monitorada, programa fora do seats.aero):
    o que a pessoa compara com a quantidade de pontos que o site do programa pedir.

    `taxas` None = taxa desconhecida: a conta sai com zero, e o texto avisa que o limite real é menor.
    `pax` acima de 1: preço e taxas são do grupo, e o limite sai por pessoa e no total, porque o
    Google devolve o total do grupo e o site do programa pode mostrar os pontos de cada passageiro.
    `custo`: o de quem transfere do banco, no lugar da régua do programa."""
    if pax < 1:
        raise ValueError("--pax precisa ser 1 ou mais")
    nome = programa.strip()
    sem_taxa = taxas is None
    taxas = 0.0 if sem_taxa else taxas
    if preco_cash - taxas <= 0:
        return (f"{nome}: as taxas (R$ {reais_br(taxas)}) igualam ou passam o preço em dinheiro "
                f"(R$ {reais_br(preco_cash)}). Pagar em dinheiro, com qualquer quantidade de pontos.")
    custo = custo or _custo_do_programa(programa, regua, hoje)
    if custo is None:
        return (f"{nome}: {FALTA_REGUA} Sem esse valor não dá pra dizer até quantos pontos a emissão "
                f"compensa. Pergunte o valor e grave com --gravar regua \"{nome}\" <valor>.")
    valor, ref, aviso = custo.valor, custo.origem, custo.avisos
    pontos = pontos_de_equilibrio(preco_cash, taxas, valor)
    total = _milhar_br(pontos)
    if pax > 1:
        cada = _milhar_br(pontos_de_equilibrio(preco_cash, taxas, valor, pax))
        limite, corte = f"menos de {cada} {custo.unidade} por pessoa ({total} no total)", f"{cada} por pessoa"
        base = f" (valores dos {pax} passageiros juntos)"
    else:
        limite, corte, base = f"menos de {total} {custo.unidade}", total, ""
    ressalva = _abaixo_do_minimo(pontos, custo)
    if ressalva and MINIMO_DO_APP not in aviso:
        aviso += " " + MINIMO_DO_APP
    das_taxas = ", sem contar as taxas" if sem_taxa else f" e R$ {reais_br(taxas)} de taxas"
    if sem_taxa:
        aviso += " " + AVISO_TAXA_EQUILIBRIO
    return (f"{nome}: a emissão passa {ref} (R$ {reais_br(valor)}) se pedir {limite}{ressalva}, "
            f"pra um preço em dinheiro de R$ {reais_br(preco_cash)}{das_taxas}{base}. "
            f"Com {corte} ou mais, o padrão é pagar em dinheiro.{aviso}")


def dinheiro_evitado(ida_e_volta: float, so_ida: float, so_volta: float, sentido: str) -> float:
    """Em ida e volta, o que a emissão tira da compra em dinheiro mais barata da viagem.

    Emitir os dois sentidos evita a compra inteira: o menor entre o bilhete único e a soma dos
    dois só-ida. Emitir um sentido só evita essa compra menos o só-ida do outro sentido, que
    continua sendo comprado. Com dois só-ida mais baratos, isso dá o próprio só-ida do sentido."""
    if sentido not in SENTIDOS:
        raise ValueError(f"sentido desconhecido: {sentido!r} (use ida, volta ou os-dois)")
    compra = min(ida_e_volta, so_ida + so_volta)
    if sentido == "os-dois":
        return compra
    return compra - (so_volta if sentido == "ida" else so_ida)


def _compra_mais_barata(ida_e_volta: float, so_ida: float, so_volta: float) -> str:
    soma = so_ida + so_volta
    if ida_e_volta < soma:
        return (f"é o ida e volta num bilhete só, R$ {reais_br(ida_e_volta)} "
                f"(os dois só-ida somam R$ {reais_br(soma)})")
    return (f"são os dois só-ida, R$ {reais_br(soma)} "
            f"(o ida e volta num bilhete só sai R$ {reais_br(ida_e_volta)})")


def _outro_sentido(sentido: str, so_ida: float, so_volta: float):
    return ("volta", so_volta) if sentido == "ida" else ("ida", so_ida)


def _nunca_compensa(sentido: str, ida_e_volta: float, so_ida: float, so_volta: float) -> str:
    outro, preco = _outro_sentido(sentido, so_ida, so_volta)
    compra = min(ida_e_volta, so_ida + so_volta)
    return (f"não compensa com nenhuma quantidade de pontos (a {outro} em só-ida, R$ {reais_br(preco)}, "
            f"custa o mesmo ou mais que a viagem inteira em dinheiro, R$ {reais_br(compra)})")


def _nota_da_viagem(ida_e_volta: float, so_ida: float, so_volta: float, sentido: str) -> str:
    """Diz de onde saiu o lado do dinheiro, pra conta poder ser refeita."""
    compra = _compra_mais_barata(ida_e_volta, so_ida, so_volta)
    evitado = dinheiro_evitado(ida_e_volta, so_ida, so_volta, sentido)
    if sentido == "os-dois":
        return (f"[IDA E VOLTA: a compra em dinheiro mais barata {compra}. Emitindo os dois sentidos, a "
                f"emissão evita os R$ {reais_br(evitado)} inteiros; milhas e taxas são a soma dos dois sentidos.]")
    outro, preco = _outro_sentido(sentido, so_ida, so_volta)
    proprio = so_ida if sentido == "ida" else so_volta
    nota = (f"[IDA E VOLTA: a compra em dinheiro mais barata {compra}. Emitindo só a {sentido}, a {outro} "
            f"continua em dinheiro, em só-ida (R$ {reais_br(preco)}): a emissão evita R$ {reais_br(evitado)}.")
    if evitado < proprio:  # só quando o bilhete único é a compra mais barata a conta do sentido muda
        nota += (f" Se a {outro} também for em milhas, a conta desta {sentido} muda: refaça contra o só-ida "
                 f"dela, com --cash {reais_br(proprio)}.")
    return nota + "]"


def equilibrio_ida_e_volta(ida_e_volta: float, so_ida: float, so_volta: float, programa: str,
                           regua: Regua = None, hoje=None, pax: int = 1, sentido: str = None,
                           taxas: float = None, custo: Custo = None) -> str:
    """Ponto de equilíbrio da viagem de ida e volta: até quantos pontos cada construção em milhas
    ainda ganha da compra em dinheiro mais barata.

    Sem `sentido`, devolve os três limites (só a ida, só a volta, os dois juntos).
    `taxas` só entra com um `sentido`; None = desconhecida, e o texto avisa que o limite real é menor.
    `custo`: o de quem transfere do banco, no lugar da régua do programa."""
    if pax < 1:
        raise ValueError("--pax precisa ser 1 ou mais")
    if sentido is None and taxas is not None:
        raise ValueError("sem --sentido o equilíbrio devolve os três limites e não sabe de qual sentido é a "
                         "taxa: passe --taxas desconhecida, ou rode um sentido por vez com a taxa dele")
    nome = programa.strip()
    custo = custo or _custo_do_programa(programa, regua, hoje)
    if custo is None:
        return (f"{nome}: {FALTA_REGUA} Sem esse valor não dá pra dizer até quantos pontos a emissão "
                f"compensa. Pergunte o valor e grave com --gravar regua \"{nome}\" <valor>.")
    valor, ref, aviso = custo.valor, custo.origem, custo.avisos
    sem_taxa = taxas is None
    desconto = 0.0 if sem_taxa else taxas
    linhas = []
    for s in (SENTIDOS if sentido is None else (sentido,)):
        rotulo = ROTULOS_DO_SENTIDO[s].replace("pontos", custo.unidade)
        evitado = dinheiro_evitado(ida_e_volta, so_ida, so_volta, s)
        if evitado <= 0:
            linhas.append(f"- {rotulo}: {_nunca_compensa(s, ida_e_volta, so_ida, so_volta)}")
            continue
        if evitado - desconto <= 0:
            linhas.append(f"- {rotulo}: as taxas (R$ {reais_br(desconto)}) igualam ou passam o que a emissão "
                          f"evita (R$ {reais_br(evitado)}): pagar em dinheiro")
            continue
        pontos = pontos_de_equilibrio(evitado, desconto, valor)
        quanto = f"{_milhar_br(pontos)} {custo.unidade}"
        if pax > 1:
            cada = _milhar_br(pontos_de_equilibrio(evitado, desconto, valor, pax))
            quanto = f"{cada} {custo.unidade} por pessoa ({_milhar_br(pontos)} no total)"
        ressalva = _abaixo_do_minimo(pontos, custo)
        if ressalva and MINIMO_DO_APP not in aviso:
            aviso += " " + MINIMO_DO_APP
        quanto += ressalva
        if s == "os-dois":
            linhas.append(f"- {rotulo}: a soma dos dois sentidos menor que {quanto}")
        else:
            outro, preco = _outro_sentido(s, so_ida, so_volta)
            linhas.append(f"- {rotulo} (a {outro} continua em dinheiro, R$ {reais_br(preco)} em só-ida): "
                          f"menos de {quanto}")
    das_taxas = "sem as taxas" if sem_taxa else f"com R$ {reais_br(taxas)} de taxas"
    if pax > 1:
        das_taxas = f"com os preços em dinheiro dos {pax} passageiros juntos, {das_taxas}"
    if sem_taxa:
        aviso += " " + AVISO_TAXA_EQUILIBRIO
    return (f"{nome}, ida e volta: a compra em dinheiro mais barata "
            f"{_compra_mais_barata(ida_e_volta, so_ida, so_volta)}. "
            f"A emissão passa {ref} (R$ {reais_br(valor)}) se pedir:\n" + "\n".join(linhas)
            + f"\nNesses números ou acima, o padrão é pagar em dinheiro. Conta feita {das_taxas}.{aviso}")


def pontos_do_banco(milhas: float, proporcao: float, bonus: float = 0) -> int:
    """Pontos do banco que viram essas milhas, arredondados pra cima.

    `proporcao`: pontos por milha. `bonus`: percentual da campanha que a pessoa viu no app."""
    return math.ceil(round(milhas * proporcao / (1 + bonus / 100), 6))


def _proporcao_em_texto(proporcao: float, bonus: float = 0) -> str:
    texto = f"{proporcao:g} por milha" + (f", com bônus de {bonus:g}%" if bonus else "")
    return texto.replace(".", ",")


def _custo_do_ponto(banco: str, hoje=None):
    """O custo de 1.000 pontos do banco, ou None sem valor em lugar nenhum.

    A régua que a pessoa gravou pro banco vence; sem ela, o preço de referência (o dela, se gravou;
    senão a média do pacote): é o que custa repor os pontos."""
    chave = chave_programa(banco)
    regua = ler_regua()
    if chave in regua.valores and chave not in regua.medias:
        return _custo_do_programa(banco, regua, hoje)
    precos, medias = _precos()
    if chave not in precos:
        return None
    if chave not in medias:
        return Custo(precos[chave], "do seu preço de referência", "")
    return _custo_do_programa(banco, Regua({chave: precos[chave]}, regua.atualizada_em, frozenset({chave})), hoje,
                              f'preco "{banco}"')


def _falta_o_custo(banco: str) -> str:
    return (f"{FALTA_PRECO} Pergunte quanto a pessoa costuma pagar por 1.000 pontos {banco} e grave com "
            f"--gravar preco \"{banco}\" <valor>.")


def _letras(nome: str) -> str:
    """"TAP Miles&Go" → "tapmilesgo"."""
    return re.sub(r"[^a-z0-9]", "", _sem_acento(nome).casefold())


def minimo_da_tabela(banco: str, programa: str):
    """O mínimo de pontos por transferência na tabela de references/fatos-programas.md, ou None fora dela.

    O nome não passa pela chave da régua, onde Qatar e Iberia são os mesmos Avios: o mínimo é por
    programa. `latam` e `LATAM Pass`, `copa` e `Copa ConnectMiles` casam pela ponta do nome."""
    bloco = _bloco(_texto(ARQUIVO_FATOS, avisar=False), "transferencia")
    linhas = [[c.strip() for c in linha.strip().strip("|").split("|")]
              for linha in (bloco.group(1) if bloco else "").strip().splitlines()]
    bancos = [_letras(c) for c in linhas[0]][1:] if linhas else []
    procurado = _letras(programa)
    if not procurado or _letras(banco) not in bancos:
        return None
    for nome, *celulas in ((_letras(linha[0]), *linha[1:]) for linha in linhas[1:]):
        if nome and (nome.startswith(procurado) or nome.endswith(procurado) or procurado.startswith(nome)):
            minimo = re.search(r"\((\d[\d.]*)\)", celulas[bancos.index(_letras(banco))])
            return int(minimo.group(1).replace(".", "")) if minimo else None
    return None


def _sem_transferencia(banco: str, programa: str) -> bool:
    """A passagem sai da loja do próprio banco (o programa `livelo` do seats.aero)?"""
    return chave_programa(banco) == chave_programa(programa)


def transferencia(banco: str, programa: str, milhas: float, proporcao: float, saldo: float = None,
                  bonus: float = 0, evitado: float = None, taxas: float = None, minimo: float = 0,
                  hoje=None) -> str:
    """Quantos pontos do banco a emissão pede, se cabem no saldo e se valem o dinheiro que ela evita.

    Pra quem tem os pontos no banco, é esta conta que decide: a régua do programa não sabe quantos
    pontos do banco cada milha custou. `milhas`, `evitado` e `taxas` são do grupo inteiro.
    `evitado` None: só a quantidade. `taxas` None: desconhecida, e o texto diz até que taxa compensa.
    `minimo`: emissão que pede menos que ele gasta o mínimo, e a conta é do que sai do banco. None: não
    conferido, e o texto diz."""
    banco, programa = banco.strip(), programa.strip()
    direto = _sem_transferencia(banco, programa)
    pedem = pontos_do_banco(milhas, proporcao, bonus)
    pontos, sobram = pedem, 0
    if direto:
        linha = f"{banco}, direto na loja do banco: {_milhar_br(pontos)} pontos, sem transferência."
    else:
        linha = (f"{banco} → {programa}: {_milhar_br(milhas)} milhas pedem {_milhar_br(pedem)} pontos "
                 f"({_proporcao_em_texto(proporcao, bonus)})")
        if pedem < (minimo or 0):
            pontos = math.ceil(minimo)
            sobram = math.floor(round(pontos * (1 + bonus / 100) / proporcao - milhas, 6))
            linha += (f", abaixo do mínimo de {_milhar_br(minimo)} por transferência: saem {_milhar_br(pontos)} "
                      f"pontos e sobram {_milhar_br(sobram)} milhas no programa. {MINIMO_DO_APP}")
        else:
            linha += "."
    cabe = saldo is None or saldo >= pontos
    if saldo is not None:
        sobra = saldo - pontos
        linha += (f" Cabe no saldo de {_milhar_br(saldo)} e sobram {_milhar_br(sobra)}." if cabe
                  else f" Não cabe no saldo de {_milhar_br(saldo)}: faltam {_milhar_br(-sobra)}.")
    if minimo is None:
        linha += " " + MINIMO_NAO_CONFERIDO.format(banco, programa)
    linhas, vale = [linha], cabe
    if evitado is not None:
        vale, conta = _rende(banco, pontos, evitado, taxas, "usar os pontos" if direto else "transferir",
                             pedem, sobram, cabe, hoje)
        linhas.append(conta)
    if vale and not direto:
        linhas.append("Antes de transferir, confira no app do banco a proporção, o mínimo e o prazo: "
                      "ponto transferido não volta pro banco.")
    return "\n".join(linhas)


def _rende(banco: str, pontos: int, evitado: float, taxas, acao: str, pedem: int, sobram: int, cabe: bool,
           hoje=None):
    """(vale usar os pontos?, a conta em texto): quanto cada 1.000 pontos do banco rendem na emissão,
    contra o que eles custam pra repor. Sem referência de custo, a decisão fica com a pessoa.

    `pontos` é o que sai do banco. Quando o mínimo obriga a transferir mais do que a emissão pede
    (`pedem`), as milhas que `sobram` só valem pra quem já tem uso pra elas. `cabe`: o saldo cobre?"""
    sem_taxa = taxas is None
    if evitado - (taxas or 0) <= 0:
        return False, (f"As taxas (R$ {reais_br(taxas or 0)}) igualam ou passam o dinheiro que a emissão evita "
                       f"(R$ {reais_br(evitado)}): pagar em dinheiro e guardar os pontos.")
    rende = milheiro(evitado, taxas or 0, pontos)
    texto = f"A emissão evita R$ {reais_br(evitado)}"
    texto += (f". Sem contar as taxas, cada 1.000 pontos {banco} rendem até" if sem_taxa
              else f" e cobra R$ {reais_br(taxas)} de taxas: cada 1.000 pontos {banco} rendem")
    texto += f" R$ {reais_br(rende)}"
    custo = _custo_do_ponto(banco, hoje)
    if custo is None:
        return cabe, f"{texto}. {_falta_o_custo(banco)}"
    dif = round(rende - custo.valor, 2)
    pos = "acima" if dif > 0 else "abaixo" if dif < 0 else "em cima"
    texto += f", {pos} {custo.origem} (R$ {reais_br(custo.valor)}): "
    if dif <= 0:
        texto += "o padrão é pagar em dinheiro e guardar os pontos."
        sem_sobra = milheiro(evitado, taxas or 0, pedem)
        if sobram and round(sem_sobra - custo.valor, 2) > 0:
            texto += (f" Só muda se você já tiver uso pras {_milhar_br(sobram)} milhas que sobram: sem contar os "
                      f"pontos delas, cada 1.000 rendem{' até' if sem_taxa else ''} R$ {reais_br(sem_sobra)}.")
        return False, texto + custo.avisos
    limite = evitado - pontos / 1000 * custo.valor
    if not cabe:
        com_taxa = f" com taxas abaixo de R$ {reais_br(limite)}" if sem_taxa else ""
        return False, f"{texto}{acao} compensaria{com_taxa}, mas o saldo não chega.{custo.avisos}"
    if not sem_taxa:
        return True, f"{texto}{acao} compensa.{custo.avisos}"
    return True, (f"{texto}{acao} compensa se as taxas ficarem abaixo de R$ {reais_br(limite)}. "
                  f"Confira a taxa no checkout do programa.{custo.avisos}")


def custo_pelo_banco(banco: str, programa: str, proporcao: float, bonus: float = 0, saldo: float = None,
                     pax: int = 1, minimo: float = 0, hoje=None):
    """O custo de 1.000 milhas do programa pra quem transfere do banco, com a conta e o alcance do
    saldo nos avisos; None sem o custo do ponto. É o que o equilíbrio usa no lugar da régua do programa.

    O limite sai em milhas do programa: "pontos", ao lado do saldo, se leria como ponto do banco.
    `minimo` None: não conferido, e o texto diz."""
    banco = banco.strip()
    ponto = _custo_do_ponto(banco, hoje)
    if ponto is None:
        return None
    direto = _sem_transferencia(banco, programa)
    valor = ponto.valor * proporcao / (1 + bonus / 100)

    def viram(pontos: float, pessoas: int = 1) -> str:
        return _milhar_br(math.floor(round(pontos / proporcao * (1 + bonus / 100) / pessoas, 6)))

    nota = f" [PONTOS DO BANCO: 1.000 pontos {banco} custam R$ {reais_br(ponto.valor)} ({ponto.origem[3:]})"
    nota += ".]" if direto else (f"; a {_proporcao_em_texto(proporcao, bonus)}, 1.000 milhas saem por "
                                 f"R$ {reais_br(valor)}.]")
    if minimo is None:
        nota += " " + MINIMO_NAO_CONFERIDO.format(banco, programa.strip())
        minimo = 0
    if saldo is not None and saldo < minimo:
        nota += (f" O saldo de {_milhar_br(saldo)} pontos {banco} não chega ao mínimo de {_milhar_br(minimo)} por "
                 f"transferência. {MINIMO_DO_APP}")
    elif saldo is not None:
        milhas = "" if direto else " milhas"
        nota += (f" O saldo de {_milhar_br(saldo)} pontos {banco} cobre até "
                 + (f"{viram(saldo, pax)}{milhas} por pessoa ({viram(saldo)} no total)." if pax > 1
                    else f"{viram(saldo)}{milhas}."))
    origem = f"do custo de quem usa pontos {banco}"
    if direto:
        return Custo(valor, origem, nota + ponto.avisos)
    return Custo(valor, origem, nota + ponto.avisos, "milhas",
                 math.floor(round(minimo / proporcao * (1 + bonus / 100), 6)))


def _do_banco(p: argparse.ArgumentParser, a: argparse.Namespace, viagem) -> str:
    """A saída do modo --banco. `viagem`: os três preços do ida e volta, ou None."""
    if bool(a.cash is not None or viagem) != (a.taxas is not None):
        p.error("pra saber se os pontos valem o dinheiro, o preço em dinheiro e --taxas andam juntos; "
                "pra saber só quantos transferir, tire os dois")
    evitado, nota = a.cash, ""
    if viagem:
        if a.sentido is None:
            p.error("em ida e volta diga o que a emissão cobre: --sentido ida, volta ou os-dois")
        evitado = dinheiro_evitado(*viagem, a.sentido)
        if evitado <= 0:
            return f"Emitir só a {a.sentido} {_nunca_compensa(a.sentido, *viagem)}. Pagar em dinheiro."
        nota = "\n" + _nota_da_viagem(*viagem, a.sentido)
    return transferencia(a.banco, a.programa, a.milhas, a.proporcao, a.saldo, a.bonus or 0, evitado,
                         None if a.taxas == TAXA_DESCONHECIDA else a.taxas, a.minimo) + nota


def _imprimir(resultado: str) -> None:
    """Os ecos da leitura saem antes do resultado, e só existem depois da conta feita."""
    print("\n".join([*dict.fromkeys(ECOS), resultado]))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cash", type=partial(numero_br, eco_milhar=True),
                   help="preço em dinheiro da mesma rota/cabine/datas, na mesma base de "
                        "passageiros de --milhas e --taxas (aceita R$ 1.234,56)")
    p.add_argument("--taxas", type=taxa_br,
                   help="taxas de emissão em R$ (aceita R$ 1.234,56), ou a palavra desconhecida "
                        "quando o cache não informa")
    p.add_argument("--milhas", type=numero_br,
                   help="milhas exigidas na emissão (50.000 → 50000)")
    p.add_argument("--programa",
                   help="programa que emite (seu valor, se gravou; senão a média do pacote)")
    p.add_argument("--estimar", action="store_true",
                   help="só diz quanto as milhas ficam em reais, pelo preço de referência")
    p.add_argument("--gravar", nargs=3, action="append", metavar=("TABELA", "PROGRAMA", "VALOR"),
                   help="guarda um valor seu em ~/.viagem-br/regua-milheiro.md. TABELA é regua "
                        "(máximo que aceita pagar) ou preco (o que costuma pagar). Pode repetir")
    p.add_argument("--equilibrio", action="store_true",
                   help="pra emissão sem número: diz até quantos pontos ela ainda passa da régua "
                        "(pede --cash, --taxas e --programa; não usa --milhas)")
    p.add_argument("--pax", type=int,
                   help="só com --equilibrio: quantos passageiros o --cash e o --taxas cobrem; "
                        "o limite sai por pessoa e no total")
    preco_br = partial(numero_br, eco_milhar=True)
    p.add_argument("--ida-e-volta", type=preco_br, metavar="R$",
                   help="viagem de ida e volta: preço em dinheiro do bilhete de ida e volta. Vai com "
                        "--so-ida e --so-volta, no lugar de --cash")
    p.add_argument("--so-ida", type=preco_br, metavar="R$",
                   help="viagem de ida e volta: só-ida em dinheiro da ida")
    p.add_argument("--so-volta", type=preco_br, metavar="R$",
                   help="viagem de ida e volta: só-ida em dinheiro da volta")
    p.add_argument("--sentido", choices=SENTIDOS,
                   help="viagem de ida e volta: o que a emissão cobre. Em os-dois, milhas e taxas "
                        "são a soma dos dois sentidos")
    p.add_argument("--banco",
                   help="banco onde estão os pontos (Livelo, Esfera...): diz quantos transferir pra cobrir "
                        "--milhas (pede --proporcao; com --cash e --taxas, diz também se valem o dinheiro)")
    p.add_argument("--proporcao", type=proporcao_br, metavar="N",
                   help="só com --banco: pontos do banco por milha (3 ou 3,5), ou o base_ratio do seats.aero (0.3333)")
    p.add_argument("--saldo", type=numero_br, metavar="PONTOS",
                   help="só com --banco: pontos que a pessoa tem no banco (60.000 → 60000)")
    p.add_argument("--bonus", type=bonus_br, metavar="PERCENTUAL",
                   help="só com --banco: bônus de transferência em percentual, quando a pessoa disser que ele está ativo")
    p.add_argument("--minimo", type=numero_br, metavar="PONTOS",
                   help="só com --banco: mínimo de pontos por transferência que o app do banco mostra. Sem ele, vale "
                        "o da tabela de references/fatos-programas.md")
    p.add_argument("--cambio", metavar="MOEDA",
                   help="última cotação PTAX do Banco Central da moeda (USD, EUR, CAD...)")
    a = p.parse_args()
    if a.pax is not None and not a.equilibrio:
        p.error("--pax só vale com --equilibrio. No cálculo do milheiro, --cash, --taxas e --milhas "
                "já entram na mesma base de passageiros")
    viagem = (a.ida_e_volta, a.so_ida, a.so_volta)
    tem_viagem = any(preco is not None for preco in viagem)
    if tem_viagem:
        if None in viagem:
            p.error("--ida-e-volta, --so-ida e --so-volta andam juntos: são os três preços em dinheiro "
                    "da viagem")
        if a.cash is not None:
            p.error("com os três preços da viagem não passe --cash: o script acha a compra mais barata e "
                    "desconta o sentido que continua em dinheiro")
        if min(viagem) <= 0:
            p.error("os três preços da viagem precisam ser maiores que zero")
        if a.estimar or a.gravar or a.cambio:
            p.error("--ida-e-volta, --so-ida e --so-volta só valem no cálculo do milheiro e no --equilibrio")
    elif a.sentido:
        p.error("--sentido pede --ida-e-volta, --so-ida e --so-volta")
    if a.banco is None:
        soltos = [nome for nome, valor in (("--proporcao", a.proporcao), ("--saldo", a.saldo), ("--bonus", a.bonus),
                                           ("--minimo", a.minimo)) if valor is not None]
        if soltos:
            p.error(f"{', '.join(soltos)}: só com --banco")
    elif a.estimar or a.gravar or a.cambio:
        p.error("--banco não combina com --estimar, --gravar nem --cambio")
    else:
        if a.programa and _sem_transferencia(a.banco, a.programa):
            if a.bonus or a.minimo or a.proporcao not in (None, 1.0):
                p.error("passagem da loja do próprio banco é paga em pontos dele, sem transferência: tire "
                        "--proporcao, --bonus e --minimo")
            a.proporcao, a.minimo = 1.0, 0
        if a.proporcao is None or a.programa is None:
            p.error("--banco pede --proporcao e --programa")
        if a.minimo is None:
            a.minimo = minimo_da_tabela(a.banco, a.programa)
        if not a.equilibrio and not a.milhas:
            p.error("--banco pede --milhas (maior que zero), ou --equilibrio pra saber até quantas compensam")
    if a.cambio:
        try:
            print(cambio(a.cambio))
        except ValueError as erro:
            p.error(str(erro))
        return
    if a.gravar:
        for tabela, programa, valor in a.gravar:
            try:
                print(gravar(tabela, programa, numero_br(valor)))
            except (ValueError, argparse.ArgumentTypeError) as erro:
                p.error(str(erro))
            except OSError as erro:
                p.error(f"não consegui gravar em {ARQUIVO_USUARIO}: {erro}")
        return
    if a.equilibrio:
        if a.taxas is None or a.programa is None or (a.cash is None and not tem_viagem):
            p.error("--equilibrio pede --cash, --taxas e --programa "
                    "(em ida e volta, os três preços da viagem no lugar de --cash)")
        taxas = None if a.taxas == TAXA_DESCONHECIDA else a.taxas
        pax = 1 if a.pax is None else a.pax
        custo = None
        if a.banco is not None:
            custo = custo_pelo_banco(a.banco, a.programa, a.proporcao, a.bonus or 0, a.saldo, max(pax, 1), a.minimo)
            if custo is None:
                _imprimir(f"{a.programa.strip()}: {_falta_o_custo(a.banco.strip())}")
                return
        try:
            if tem_viagem:
                resultado = equilibrio_ida_e_volta(*viagem, a.programa, pax=pax, sentido=a.sentido, taxas=taxas,
                                                   custo=custo)
            else:
                resultado = equilibrio(a.cash, taxas, a.programa, pax=pax, custo=custo)
        except ValueError as erro:
            p.error(str(erro))
        _imprimir(resultado)
        return
    if a.milhas is None or a.programa is None:
        p.error("--milhas e --programa são obrigatórios (ou use --gravar, --equilibrio ou --cambio)")
    desconhecida = a.taxas == TAXA_DESCONHECIDA
    if a.banco is not None:
        _imprimir(_do_banco(p, a, viagem if tem_viagem else None))
        return
    if a.estimar:
        resultado = estimar(a.milhas, a.programa, None if desconhecida else a.taxas)
    else:
        if a.taxas is None or (a.cash is None and not tem_viagem):
            p.error("--cash e --taxas são obrigatórios fora do modo --estimar "
                    "(em ida e volta, os três preços da viagem no lugar de --cash)")
        if a.milhas == 0:
            p.error("--milhas 0 não divide: conferir o valor")
        taxas = 0.0 if desconhecida else a.taxas
        if tem_viagem:
            if a.sentido is None:
                p.error("em ida e volta diga o que a emissão cobre: --sentido ida, volta ou os-dois")
            evitado = dinheiro_evitado(*viagem, a.sentido)
            if evitado <= 0:
                resultado = f"Emitir só a {a.sentido} {_nunca_compensa(a.sentido, *viagem)}. Pagar em dinheiro."
                desconhecida = False
            else:
                resultado = (comparar(milheiro(evitado, taxas, a.milhas), a.programa)
                             + " " + _nota_da_viagem(*viagem, a.sentido))
        else:
            resultado = comparar(milheiro(a.cash, taxas, a.milhas), a.programa)
        if desconhecida:
            resultado += " " + AVISO_TAXA
    _imprimir(resultado)


if __name__ == "__main__":
    main()
