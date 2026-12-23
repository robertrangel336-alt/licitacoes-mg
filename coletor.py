import json, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

API = "https://pncp.gov.br/api/consulta/v1/contratacoes/proposta"
# 4 e 5: concorrencia, 6 e 7: pregao, 8: dispensa, 12: credenciamento
MODALIDADES = [4, 5, 6, 7, 8, 12]
BRASILIA = timezone(timedelta(hours=-3))


def baixar(params):
    url = API + "?" + urllib.parse.urlencode(params)
    for tentativa in range(5):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "busca-licitacoes-mg"})
            with urllib.request.urlopen(req, timeout=60) as r:
                if r.status == 204:
                    return {"data": [], "totalPaginas": 0}
                return json.load(r)
        except Exception as erro:
            print("Falhou:", erro, url)
            time.sleep(10 * (tentativa + 1))
    raise RuntimeError("PNCP nao respondeu")


def resumir(c):
    orgao = c.get("orgaoEntidade") or {}
    unidade = c.get("unidadeOrgao") or {}
    return {
        "id": c.get("numeroControlePNCP"),
        "objeto": c.get("objetoCompra") or "",
        "numero": c.get("numeroCompra") or "",
        "processo": c.get("processo") or "",
        "orgao": orgao.get("razaoSocial") or "",
        "unidade": unidade.get("nomeUnidade") or "",
        "cidade": unidade.get("municipioNome") or "",
        "modalidade": c.get("modalidadeNome") or "",
        "esfera": orgao.get("esferaId") or "",
        "poder": orgao.get("poderId") or "",
        "instrumento": c.get("tipoInstrumentoConvocatorioNome") or "",
        "srp": bool(c.get("srp")),
        "publicado": c.get("dataPublicacaoPncp") or "",
        "origem": c.get("linkSistemaOrigem") or "",
        "valor": c.get("valorTotalEstimado"),
        "disputa": c.get("modoDisputaNome") or "",
        "prazo": c.get("dataEncerramentoProposta"),
        "plataforma": c.get("usuarioNome") or "",
        "link": "https://pncp.gov.br/app/editais/%s/%s/%s" % (orgao.get("cnpj"), c.get("anoCompra"), c.get("sequencialCompra")),
    }


def coletar(buscar=baixar):
    agora = datetime.now(BRASILIA)
    fim = (agora + timedelta(days=120)).strftime("%Y%m%d")
    itens = {}
    for modalidade in MODALIDADES:
        pagina = 1
        while True:
            r = buscar({"dataFinal": fim, "uf": "MG", "codigoModalidadeContratacao": modalidade,
                        "pagina": pagina, "tamanhoPagina": 50})
            for c in r.get("data") or []:
                item = resumir(c)
                itens[item["id"]] = item
            if pagina >= (r.get("totalPaginas") or 0):
                break
            pagina += 1
            time.sleep(0.5)
    return {"atualizado": agora.isoformat(timespec="minutes"),
            "itens": sorted(itens.values(), key=lambda i: i["prazo"] or "9999")}


if __name__ == "__main__":
    dados = coletar()
    if not dados["itens"]:
        sys.exit("Nenhum resultado: mantendo o site anterior")
    with open("dados.json", "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)
    print(len(dados["itens"]), "licitacoes salvas")
