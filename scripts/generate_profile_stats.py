"""Generate profile graphics from public personal repositories only."""
import base64
import collections
import html
import json
import os
from pathlib import Path
import re
import tomllib
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/stats"
CONFIG = json.loads((ROOT / "config/technologies.json").read_text())
OWNER = "JackOrmston"
GREEN, PAPER, RUST, SLATE, INK = "#253D35", "#F1EBDD", "#BB785A", "#82969D", "#292B2D"

def get(url, github=True, optional=False):
    headers = {"User-Agent": "portfolio-stats"}
    if github:
        headers["Accept"] = "application/vnd.github+json"
        if os.getenv("GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        if optional and exc.code == 404:
            return None
        raise

def api(path):
    return json.loads(get("https://api.github.com" + path))

def repositories():
    page = 1
    while True:
        batch = api(f"/users/{OWNER}/repos?type=owner&per_page=100&page={page}")
        for repo in batch:
            if (repo["owner"]["login"].lower() == OWNER.lower()
                and not repo["private"] and not repo["fork"] and not repo["archived"]
                and repo["name"].lower() != OWNER.lower()):
                yield repo
        if len(batch) < 100:
            break
        page += 1

def dependencies(repo):
    names = set()
    for filename in ("pyproject.toml", "requirements.txt", "package.json"):
        raw = get(f"https://api.github.com/repos/{repo['full_name']}/contents/{filename}", optional=True)
        if raw is None:
            continue
        obj = json.loads(raw)
        if obj.get("encoding") != "base64":
            continue
        content = base64.b64decode(obj["content"]).decode("utf-8")
        if filename == "pyproject.toml":
            try:
                project = tomllib.loads(content).get("project", {})
                items = project.get("dependencies", [])
            except tomllib.TOMLDecodeError:
                continue
        elif filename == "package.json":
            try:
                package = json.loads(content)
                items = list(package.get("dependencies", {})) + list(package.get("devDependencies", {}))
            except json.JSONDecodeError:
                continue
        else:
            items = content.splitlines()
        for item in items:
            match = re.match(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)", item.strip())
            if match:
                name = re.sub(r"[-_.]+", "-", match.group(1).lower())
                if name in CONFIG["dependencies"]:
                    names.add(CONFIG["dependencies"][name])
    return names

def text(x,y,value,size=16,color=GREEN,serif=False):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-family="{"Georgia,serif" if serif else "Arial,sans-serif"}">{html.escape(str(value))}</text>'

def rect(x,y,w,h,fill,rx=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"/>'

def svg(body,height,bg,title):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{height}" viewBox="0 0 800 {height}"><title>{html.escape(title)}</title>{rect(0,0,800,height,bg,6)}{body}</svg>\n'

# Local pictograms for technologies without a supported Simple Icons mark.
LOCAL_ICONS = {
    "SQL": "<g fill=\"#F1EBDD\" stroke=\"none\"><ellipse cx=\"12\" cy=\"5\" rx=\"9\" ry=\"3.5\"/><path d=\"M3 8c4 3 14 3 18 0v4c-4 4-14 4-18 0zM3 15c4 3 14 3 18 0v4c0 5-18 5-18 0z\"/></g>",
    "NetworkX": "<path d=\"M5 5l14 2-7 7-7-9M12 14l-7 6 14-1-7-5M19 7v12\"/><g fill=\"#F1EBDD\"><circle cx=\"5\" cy=\"5\" r=\"2\"/><circle cx=\"19\" cy=\"7\" r=\"2\"/><circle cx=\"12\" cy=\"14\" r=\"2\"/><circle cx=\"5\" cy=\"20\" r=\"2\"/><circle cx=\"19\" cy=\"19\" r=\"2\"/></g>",
    "Power BI": "<g stroke=\"none\"><rect x=\"14\" y=\"2\" width=\"8\" height=\"20\" rx=\"2\" fill=\"#F1EBDD\"/><rect x=\"8\" y=\"8\" width=\"8\" height=\"14\" rx=\"2\" fill=\"#F1EBDD\" stroke=\"#253D35\" stroke-width=\"0.8\"/><rect x=\"2\" y=\"14\" width=\"8\" height=\"8\" rx=\"2\" fill=\"#F1EBDD\" stroke=\"#253D35\" stroke-width=\"0.8\"/></g>"
}
LOCAL_ICONS.update({
    "Vertex AI": "<path d=\"M12 2L22 20H2Z M7 15L12 6 17 15Z\" fill=\"#F1EBDD\" fill-rule=\"evenodd\"/>",
    "RAG": "<rect x=\"2\" y=\"3\" width=\"8\" height=\"13\" rx=\"1\"/><path d=\"M4 7H8M4 10H8M10 12H15V7H21V20H15V15H10\"/>",
    "Vector search": "<circle cx=\"10\" cy=\"10\" r=\"7\"/><path d=\"M15 15L22 22M6 12L10 6 14 12\"/><circle cx=\"10\" cy=\"6\" r=\"1\" fill=\"#F1EBDD\"/>",
    "Embeddings": "<path d=\"M3 20V4M3 20H22M3 20L17 6M3 20L21 13M3 20L10 3\"/><path d=\"M14 6H17V9M18 13H21V16M7 3H10V6\"/>",
    "PHP": "<path fill=\"#F1EBDD\" stroke=\"none\" d=\"M7.01 10.207h-.944l-.515 2.648h.838c.556 0 .97-.105 1.242-.314.272-.21.455-.559.55-1.049.092-.47.05-.802-.124-.995-.175-.193-.523-.29-1.047-.29zM12 5.688C5.373 5.688 0 8.514 0 12s5.373 6.313 12 6.313S24 15.486 24 12c0-3.486-5.373-6.312-12-6.312zm-3.26 7.451c-.261.25-.575.438-.917.551-.336.108-.765.164-1.285.164H5.357l-.327 1.681H3.652l1.23-6.326h2.65c.797 0 1.378.209 1.744.628.366.418.476 1.002.33 1.752a2.836 2.836 0 0 1-.305.847c-.143.255-.33.49-.561.703zm4.024.715l.543-2.799c.063-.318.039-.536-.068-.651-.107-.116-.336-.174-.687-.174H11.46l-.704 3.625H9.388l1.23-6.327h1.367l-.327 1.682h1.218c.767 0 1.295.134 1.586.401s.378.7.263 1.299l-.572 2.944h-1.389zm7.597-2.265a2.782 2.782 0 0 1-.305.847c-.143.255-.33.49-.561.703a2.44 2.44 0 0 1-.917.551c-.336.108-.765.164-1.286.164h-1.18l-.327 1.682h-1.378l1.23-6.326h2.649c.797 0 1.378.209 1.744.628.366.417.477 1.001.331 1.751zM17.766 10.207h-.943l-.516 2.648h.838c.557 0 .971-.105 1.242-.314.272-.21.455-.559.551-1.049.092-.47.049-.802-.125-.995s-.524-.29-1.047-.29z\"/>",
    "JavaScript": "<path fill=\"#F1EBDD\" stroke=\"none\" d=\"M0 0h24v24H0V0zm22.034 18.276c-.175-1.095-.888-2.015-3.003-2.873-.736-.345-1.554-.585-1.797-1.14-.091-.33-.105-.51-.046-.705.15-.646.915-.84 1.515-.66.39.12.75.42.976.9 1.034-.676 1.034-.676 1.755-1.125-.27-.42-.404-.601-.586-.78-.63-.705-1.469-1.065-2.834-1.034l-.705.089c-.676.165-1.32.525-1.71 1.005-1.14 1.291-.811 3.541.569 4.471 1.365 1.02 3.361 1.244 3.616 2.205.24 1.17-.87 1.545-1.966 1.41-.811-.18-1.26-.586-1.755-1.336l-1.83 1.051c.21.48.45.689.81 1.109 1.74 1.756 6.09 1.666 6.871-1.004.029-.09.24-.705.074-1.65l.046.067zm-8.983-7.245h-2.248c0 1.938-.009 3.864-.009 5.805 0 1.232.063 2.363-.138 2.711-.33.689-1.18.601-1.566.48-.396-.196-.597-.466-.83-.855-.063-.105-.11-.196-.127-.196l-1.825 1.125c.305.63.75 1.172 1.324 1.517.855.51 2.004.675 3.207.405.783-.226 1.458-.691 1.811-1.411.51-.93.402-2.07.397-3.346.012-2.054 0-4.109 0-6.179l.004-.056z\"/>",
    "CSS": "<path fill=\"#F1EBDD\" stroke=\"none\" d=\"M1.5 0h21l-1.91 21.563L11.977 24l-8.565-2.438L1.5 0zm17.09 4.413L5.41 4.41l.213 2.622 10.125.002-.255 2.716h-6.64l.24 2.573h6.182l-.366 3.523-2.91.804-2.956-.81-.188-2.11h-2.61l.29 3.855L12 19.288l5.373-1.53L18.59 4.414z\"/>",
    "Gemini": "<path fill=\"#F1EBDD\" stroke=\"none\" d=\"M11.04 19.32Q12 21.51 12 24q0-2.49.93-4.68.96-2.19 2.58-3.81t3.81-2.55Q21.51 12 24 12q-2.49 0-4.68-.93a12.3 12.3 0 0 1-3.81-2.58 12.3 12.3 0 0 1-2.58-3.81Q12 2.49 12 0q0 2.49-.96 4.68-.93 2.19-2.55 3.81a12.3 12.3 0 0 1-3.81 2.58Q2.49 12 0 12q2.49 0 4.68.96 2.19.93 3.81 2.55t2.55 3.81\"/>",
    "OpenAI": "<path fill=\"#F1EBDD\" stroke=\"none\" d=\"M22.2819 9.8211a5.9847 5.9847 0 0 0-.5157-4.9108 6.0462 6.0462 0 0 0-6.5098-2.9A6.0651 6.0651 0 0 0 4.9807 4.1818a5.9847 5.9847 0 0 0-3.9977 2.9 6.0462 6.0462 0 0 0 .7427 7.0966 5.98 5.98 0 0 0 .511 4.9107 6.051 6.051 0 0 0 6.5146 2.9001A5.9847 5.9847 0 0 0 13.2599 24a6.0557 6.0557 0 0 0 5.7718-4.2058 5.9894 5.9894 0 0 0 3.9977-2.9001 6.0557 6.0557 0 0 0-.7475-7.0729zm-9.022 12.6081a4.4755 4.4755 0 0 1-2.8764-1.0408l.1419-.0804 4.7783-2.7582a.7948.7948 0 0 0 .3927-.6813v-6.7369l2.02 1.1686a.071.071 0 0 1 .038.052v5.5826a4.504 4.504 0 0 1-4.4945 4.4944zm-9.6607-4.1254a4.4708 4.4708 0 0 1-.5346-3.0137l.142.0852 4.783 2.7582a.7712.7712 0 0 0 .7806 0l5.8428-3.3685v2.3324a.0804.0804 0 0 1-.0332.0615L9.74 19.9502a4.4992 4.4992 0 0 1-6.1408-1.6464zM2.3408 7.8956a4.485 4.485 0 0 1 2.3655-1.9728V11.6a.7664.7664 0 0 0 .3879.6765l5.8144 3.3543-2.0201 1.1685a.0757.0757 0 0 1-.071 0l-4.8303-2.7865A4.504 4.504 0 0 1 2.3408 7.872zm16.5963 3.8558L13.1038 8.364 15.1192 7.2a.0757.0757 0 0 1 .071 0l4.8303 2.7913a4.4944 4.4944 0 0 1-.6765 8.1042v-5.6772a.79.79 0 0 0-.407-.667zm2.0107-3.0231l-.142-.0852-4.7735-2.7818a.7759.7759 0 0 0-.7854 0L9.409 9.2297V6.8974a.0662.0662 0 0 1 .0284-.0615l4.8303-2.7866a4.4992 4.4992 0 0 1 6.6802 4.66zM8.3065 12.863l-2.02-1.1638a.0804.0804 0 0 1-.038-.0567V6.0742a4.4992 4.4992 0 0 1 7.3757-3.4537l-.142.0805L8.704 5.459a.7948.7948 0 0 0-.3927.6813zm1.0976-2.3654l2.602-1.4998 2.6069 1.4998v2.9994l-2.5974 1.4997-2.6067-1.4997Z\"/>",
    "Cloud Run": "<path fill=\"#F1EBDD\" stroke=\"none\" d=\"M12.19 2.38a9.344 9.344 0 0 0-9.234 6.893c.053-.02-.055.013 0 0-3.875 2.551-3.922 8.11-.247 10.941l.006-.007-.007.03a6.717 6.717 0 0 0 4.077 1.356h5.173l.03.03h5.192c6.687.053 9.376-8.605 3.835-12.35a9.365 9.365 0 0 0-2.821-4.552l-.043.043.006-.05A9.344 9.344 0 0 0 12.19 2.38zm-.358 4.146c1.244-.04 2.518.368 3.486 1.15a5.186 5.186 0 0 1 1.862 4.078v.518c3.53-.07 3.53 5.262 0 5.193h-5.193l-.008.009v-.04H6.785a2.59 2.59 0 0 1-1.067-.23h.001a2.597 2.597 0 1 1 3.437-3.437l3.013-3.012A6.747 6.747 0 0 0 8.11 8.24c.018-.01.04-.026.054-.023a5.186 5.186 0 0 1 3.67-1.69z\"/>",
    "Docker": "<path fill=\"#F1EBDD\" stroke=\"none\" d=\"M13.983 11.078h2.119a.186.186 0 00.186-.185V9.006a.186.186 0 00-.186-.186h-2.119a.185.185 0 00-.185.185v1.888c0 .102.083.185.185.185m-2.954-5.43h2.118a.186.186 0 00.186-.186V3.574a.186.186 0 00-.186-.185h-2.118a.185.185 0 00-.185.185v1.888c0 .102.082.185.185.185m0 2.716h2.118a.187.187 0 00.186-.186V6.29a.186.186 0 00-.186-.185h-2.118a.185.185 0 00-.185.185v1.887c0 .102.082.185.185.186m-2.93 0h2.12a.186.186 0 00.184-.186V6.29a.185.185 0 00-.185-.185H8.1a.185.185 0 00-.185.185v1.887c0 .102.083.185.185.186m-2.964 0h2.119a.186.186 0 00.185-.186V6.29a.185.185 0 00-.185-.185H5.136a.186.186 0 00-.186.185v1.887c0 .102.084.185.186.186m5.893 2.715h2.118a.186.186 0 00.186-.185V9.006a.186.186 0 00-.186-.186h-2.118a.185.185 0 00-.185.185v1.888c0 .102.082.185.185.185m-2.93 0h2.12a.185.185 0 00.184-.185V9.006a.185.185 0 00-.184-.186h-2.12a.185.185 0 00-.184.185v1.888c0 .102.083.185.185.185m-2.964 0h2.119a.185.185 0 00.185-.185V9.006a.185.185 0 00-.184-.186h-2.12a.186.186 0 00-.186.186v1.887c0 .102.084.185.186.185m-2.92 0h2.12a.185.185 0 00.184-.185V9.006a.185.185 0 00-.184-.186h-2.12a.185.185 0 00-.184.185v1.888c0 .102.082.185.185.185M23.763 9.89c-.065-.051-.672-.51-1.954-.51-.338.001-.676.03-1.01.087-.248-1.7-1.653-2.53-1.716-2.566l-.344-.199-.226.327c-.284.438-.49.922-.612 1.43-.23.97-.09 1.882.403 2.661-.595.332-1.55.413-1.744.42H.751a.751.751 0 00-.75.748 11.376 11.376 0 00.692 4.062c.545 1.428 1.355 2.48 2.41 3.124 1.18.723 3.1 1.137 5.275 1.137.983.003 1.963-.086 2.93-.266a12.248 12.248 0 003.823-1.389c.98-.567 1.86-1.288 2.61-2.136 1.252-1.418 1.998-2.997 2.553-4.4h.221c1.372 0 2.215-.549 2.68-1.009.309-.293.55-.65.707-1.046l.098-.288Z\"/>"
})

def icon(name,x,y):
    if name in LOCAL_ICONS:
        return f'<g transform="translate({x},{y}) scale(1.2)" fill="none" stroke="#F1EBDD" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{LOCAL_ICONS[name]}</g>'
    slug = CONFIG["icons"].get(name)
    if slug:
        try:
            raw = get(f"https://cdn.jsdelivr.net/npm/simple-icons@14.15.0/icons/{slug}.svg", github=False, optional=True)
            if raw:
                # Extract only the path data, not arbitrary external markup.
                match = re.search(r'<path d="([^"]+)"', raw.decode())
                if match and re.fullmatch(r"[MmZzLlHhVvCcSsQqTtAa0-9., +eE-]+", match.group(1)):
                    return f'<g transform="translate({x},{y}) scale(1.2)"><path fill="{PAPER}" d="{match.group(1)}"/></g>'
        except (OSError, UnicodeError):
            pass
    return text(x+1,y+20,name[:2].upper(),14,PAPER)

def toolkit(detected):
    groups = {k:list(v) for k,v in CONFIG["groups"].items()}
    body = text(30,35,"TECHNICAL TOOLKIT / 01",13)+text(30,72,"Languages & technologies",30,serif=True)+rect(30,88,740,1,RUST)
    y=120
    for label,names in groups.items():
        body += text(30,y,label,20,serif=True)
        for i,name in enumerate(names):
            x=30+(i%5)*148
            yy=y+18+(i//5)*65
            body += rect(x,yy,38,38,GREEN,5)+icon(name,x+5,yy+5)+text(x+46,yy+24,name,14)
        y += 30+((len(names)+4)//5)*65
    body += text(30,y,"Curated technologies used across my professional and personal projects.",12)
    return svg(body,y+25,PAPER,"Technical toolkit")

def insights(count,langs,detected):
    body=text(30,35,"REPOSITORY INSIGHTS / 02",13,PAPER)+text(30,72,"Language distribution",30,PAPER,True)
    total=sum(langs.values())
    if total:
        top=langs.most_common(5)
        if len(langs)>5:
            top.append(("Other",total-sum(v for _,v in top)))
        colors=[PAPER,RUST,SLATE,"#A9AD92","#D4B8A0","#687D70"]
        x=30
        for i,(name,value) in enumerate(top):
            w=740*value/total
            body+=rect(x,92,w,20,colors[i])
            x+=w
            xx=30+(i%2)*370; yy=145+(i//2)*28
            body+=rect(xx,yy-10,10,10,colors[i],2)+text(xx+18,yy,f"{name} — {value/total:.1%}",15,PAPER)
    else:
        body+=text(30,110,"No public project language data yet.",18,PAPER)
        body+=text(30,138,"Statistics will appear as projects are published.",14,PAPER)
    divider = 145 + ((len(top)-1)//2)*28 + 25 if total else 160
    body+=rect(30,divider,740,1,SLATE)+text(30,divider+38,count,30,PAPER)+text(30,divider+60,"Public repositories",14,PAPER)+text(400,divider+38,len(detected),30,PAPER)+text(400,divider+60,"Recognised dependencies",14,PAPER)+text(30,divider+95,"Public personal repositories only · language share by GitHub-reported bytes",12,PAPER)
    return svg(body,divider+115,GREEN,"Public repository insights")

def main():
    repos=list(repositories())
    langs=collections.Counter()
    detected=set()
    for repo in repos:
        langs.update(api(f"/repos/{repo['full_name']}/languages"))
        detected.update(dependencies(repo))
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"technologies.svg").write_text(toolkit(detected),encoding="utf-8")
    (OUT/"languages.svg").write_text(insights(len(repos),langs,detected),encoding="utf-8")

if __name__ == "__main__":
    main()
