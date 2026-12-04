"""Gera os cartões SVG do perfil (atividade e linguagens), em versão clara e escura.

Usa só a biblioteca padrão. Precisa de GITHUB_TOKEN no ambiente.
Uso: python gerar_cards.py <usuario> <pasta_saida>
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

API = "https://api.github.com/graphql"

TEMAS = {
    "claro": {
        "fundo": "#ffffff", "borda": "#d0d7de", "texto": "#1f2328",
        "suave": "#59636e", "grade": "#eaeef2", "barra": "#2da44e", "barra_vazia": "#ebedf0",
    },
    "escuro": {
        "fundo": "#0d1117", "borda": "#30363d", "texto": "#e6edf3",
        "suave": "#9198a1", "grade": "#21262d", "barra": "#3fb950", "barra_vazia": "#161b22",
    },
}

FONTE = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
# Linguagens que o GitHub detecta errado nos projetos (arquivos de dados, scripts de build).
IGNORAR = {"NASL", "SourcePawn", "PLpgSQL", "CMake", "Batchfile", "Shell"}

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def consulta(query, variaveis):
    corpo = json.dumps({"query": query, "variables": variaveis}).encode()
    req = urllib.request.Request(API, data=corpo, headers={
        "Authorization": "bearer " + os.environ["GITHUB_TOKEN"],
        "Content-Type": "application/json",
        "User-Agent": "cards-perfil",
    })
    with urllib.request.urlopen(req, timeout=60) as r:
        resposta = json.load(r)
    if resposta.get("errors"):
        raise SystemExit(json.dumps(resposta["errors"], ensure_ascii=False))
    return resposta["data"]


def coletar(usuario):
    base = consulta("""
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionYears
          totalCommitContributions
          totalPullRequestContributions
          contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
        }
        repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
          totalCount
          nodes {
            stargazerCount
            releases { totalCount }
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges { size node { name color } }
            }
          }
        }
      }
    }""", {"login": usuario})["user"]

    cc = base["contributionsCollection"]
    commits_total = 0
    for ano in cc["contributionYears"]:
        inicio = f"{ano}-01-01T00:00:00Z"
        fim = f"{ano}-12-31T23:59:59Z"
        d = consulta("""
        query($login: String!, $de: DateTime!, $ate: DateTime!) {
          user(login: $login) { contributionsCollection(from: $de, to: $ate) { totalCommitContributions } }
        }""", {"login": usuario, "de": inicio, "ate": fim})
        commits_total += d["user"]["contributionsCollection"]["totalCommitContributions"]

    por_mes = {}
    for semana in cc["contributionCalendar"]["weeks"]:
        for dia in semana["contributionDays"]:
            chave = dia["date"][:7]
            por_mes[chave] = por_mes.get(chave, 0) + dia["contributionCount"]

    hoje = dt.date.today()
    meses = []
    ano, mes = hoje.year, hoje.month
    for _ in range(12):
        meses.append((ano, mes))
        mes -= 1
        if mes == 0:
            ano, mes = ano - 1, 12
    meses.reverse()
    serie = [(MESES[m - 1], por_mes.get(f"{a}-{m:02d}", 0)) for a, m in meses]

    linguagens = {}
    cores = {}
    repos = base["repositories"]["nodes"]
    for repo in repos:
        for e in repo["languages"]["edges"]:
            nome = e["node"]["name"]
            if nome in IGNORAR:
                continue
            linguagens[nome] = linguagens.get(nome, 0) + e["size"]
            cores[nome] = e["node"]["color"] or "#8b949e"

    return {
        "contribuicoes": cc["contributionCalendar"]["totalContributions"],
        "commits_ano": cc["totalCommitContributions"],
        "commits_total": commits_total,
        "prs": cc["totalPullRequestContributions"],
        "repos": base["repositories"]["totalCount"],
        "releases": sum(r["releases"]["totalCount"] for r in repos),
        "estrelas": sum(r["stargazerCount"] for r in repos),
        "desde": min(cc["contributionYears"]),
        "serie": serie,
        "linguagens": sorted(linguagens.items(), key=lambda x: -x[1]),
        "cores": cores,
    }


def moldura(t, largura, altura, titulo, conteudo):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" viewBox="0 0 {largura} {altura}" role="img" aria-label="{escape(titulo)}">
<style>
  text {{ font-family: {FONTE}; fill: {t['texto']}; }}
  .titulo {{ font-size: 15px; font-weight: 600; }}
  .rotulo {{ font-size: 12px; fill: {t['suave']}; }}
  .valor {{ font-size: 22px; font-weight: 600; }}
  .mini {{ font-size: 10px; fill: {t['suave']}; }}
  .barra {{ animation: sobe .8s ease-out both; transform-box: fill-box; transform-origin: bottom; }}
  @keyframes sobe {{ from {{ transform: scaleY(0); }} to {{ transform: scaleY(1); }} }}
</style>
<rect x="0.5" y="0.5" width="{largura - 1}" height="{altura - 1}" rx="8" fill="{t['fundo']}" stroke="{t['borda']}"/>
<text x="24" y="36" class="titulo">{escape(titulo)}</text>
{conteudo}
</svg>
"""


def card_perfil(d, t):
    largura, altura = 860, 250
    partes = []

    # Números
    numeros = [
        (d["contribuicoes"], "Contribuições", "no último ano"),
        (d["commits_total"], "Commits públicos", f"desde {d['desde']}"),
        (d["repos"], "Repositórios", "públicos"),
        (d["releases"], "Releases", "publicadas"),
    ]
    for i, (valor, rotulo, detalhe) in enumerate(numeros):
        x, y = 24 + (i % 2) * 120, 92 + (i // 2) * 72
        partes.append(f'<text x="{x}" y="{y}" class="valor">{valor}</text>')
        partes.append(f'<text x="{x}" y="{y + 20}" class="rotulo">{escape(rotulo)}</text>')
        partes.append(f'<text x="{x}" y="{y + 34}" class="mini">{escape(detalhe)}</text>')

    partes.append(f'<line x1="268" x2="268" y1="60" y2="{altura - 24}" stroke="{t["grade"]}"/>')

    # Contribuições por mês
    gx, gy, gl, ga = 292, 78, 280, 120
    maximo = max([v for _, v in d["serie"]] + [1])
    passo = gl / len(d["serie"])
    lb = passo * 0.6
    partes.append(f'<text x="{gx}" y="64" class="rotulo">Contribuições por mês</text>')
    for k in range(4):
        yy = gy + ga * k / 3
        partes.append(f'<line x1="{gx}" x2="{gx + gl}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="{t["grade"]}"/>')
    for i, (mes, valor) in enumerate(d["serie"]):
        x = gx + i * passo + (passo - lb) / 2
        h = ga * valor / maximo if valor else 2
        h = max(h, 2)
        cor = t["barra"] if valor else t["barra_vazia"]
        partes.append(
            f'<rect class="barra" style="animation-delay:{i * 0.04:.2f}s" x="{x:.1f}" y="{gy + ga - h:.1f}" '
            f'width="{lb:.1f}" height="{h:.1f}" rx="2" fill="{cor}"><title>{mes}: {valor}</title></rect>')
        partes.append(f'<text x="{x + lb / 2:.1f}" y="{gy + ga + 18}" class="mini" text-anchor="middle">{mes}</text>')

    partes.append(f'<line x1="596" x2="596" y1="60" y2="{altura - 24}" stroke="{t["grade"]}"/>')

    # Linguagens
    total = sum(v for _, v in d["linguagens"]) or 1
    top = d["linguagens"][:5]
    outros = total - sum(v for _, v in top)
    itens = [(n, v, d["cores"][n]) for n, v in top]
    if outros > 0:
        itens.append(("Outras", outros, "#8b949e"))
    x0, y0, lb = 620, 78, largura - 620 - 24
    partes.append(f'<text x="{x0}" y="64" class="rotulo">Linguagens</text>')
    partes.append(f'<clipPath id="c"><rect x="{x0}" y="{y0}" width="{lb}" height="8" rx="4"/></clipPath>')
    partes.append('<g clip-path="url(#c)">')
    x = x0
    for nome, valor, cor in itens:
        w = lb * valor / total
        partes.append(f'<rect x="{x:.1f}" y="{y0}" width="{w + 0.5:.1f}" height="8" fill="{cor}"/>')
        x += w
    partes.append("</g>")
    for i, (nome, valor, cor) in enumerate(itens):
        yy = y0 + 34 + i * 24
        partes.append(f'<circle cx="{x0 + 5}" cy="{yy - 4}" r="4.5" fill="{cor}"/>')
        partes.append(f'<text x="{x0 + 16}" y="{yy}" font-size="13">{escape(nome)}</text>')
        partes.append(f'<text x="{x0 + lb}" y="{yy}" class="rotulo" text-anchor="end">{100 * valor / total:.1f}%</text>')

    return moldura(t, largura, altura, "Atividade no GitHub", "\n".join(partes))


def main():
    usuario, saida = sys.argv[1], sys.argv[2]
    os.makedirs(saida, exist_ok=True)
    d = coletar(usuario)
    for nome_tema, tema in TEMAS.items():
        with open(os.path.join(saida, f"perfil-{nome_tema}.svg"), "w", encoding="utf-8") as f:
            f.write(card_perfil(d, tema))
    estado = json.dumps({k: v for k, v in d.items() if k != "cores"}, ensure_ascii=False, sort_keys=True)
    # Usado pelo workflow para saber se algo mudou desde a última publicação.
    with open(os.path.join(saida, "estado.json"), "w", encoding="utf-8") as f:
        f.write(estado + "\n")
    print(estado)


if __name__ == "__main__":
    main()
