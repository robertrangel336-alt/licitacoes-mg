import json, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

API = "https://pncp.gov.br/api/consulta/v1/contratacoes/proposta"
# Consulta todos os codigos, para nao deixar nenhuma modalidade de fora.
# 1 a 13 sao conhecidos; os acima disso podem nao existir e sao ignorados se o PNCP recusar.
MODALIDADES = range(1, 20)
ULTIMO_CONHECIDO = 13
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
        except urllib.error.HTTPError as erro:
            if erro.code in (400, 404, 422) and params["codigoModalidadeContratacao"] > ULTIMO_CONHECIDO:
                return {"data": [], "totalPaginas": 0}
            print("Falhou:", erro, url)
            time.sleep(10 * (tentativa + 1))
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
    itens = {}
    esperado = obtido = 0
    for modalidade in MODALIDADES:
        ids, total = set(), 0
        # Se a lista mudar durante a leitura, um registro pode pular de pagina:
        # confere com o total informado e le de novo se faltar.
        for passada in range(3):
            pagina = 1
            while True:
                r = buscar({"dataFinal": "20501231", "uf": "MG", "codigoModalidadeContratacao": modalidade,
                            "pagina": pagina, "tamanhoPagina": 50})
                total = r.get("totalRegistros") or total
                for c in r.get("data") or []:
                    item = resumir(c)
                    itens[item["id"]] = item
                    ids.add(item["id"])
                if pagina >= (r.get("totalPaginas") or 0):
                    break
                pagina += 1
                time.sleep(0.5)
            if len(ids) >= total:
                break
        print("Modalidade", modalidade, ":", len(ids), "de", total)
        esperado += total
        obtido += len(ids)
    return {"atualizado": agora.isoformat(timespec="minutes"),
            "conferencia": {"pncp": esperado, "site": obtido},
            "itens": sorted(itens.values(), key=lambda i: i["prazo"] or "9999")}


if __name__ == "__main__":
    dados = coletar()
    if not dados["itens"]:
        sys.exit("Nenhum resultado: mantendo o site anterior")
    with open("dados.json", "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)
    print(len(dados["itens"]), "licitacoes salvas")
