import os

caminho_arquivo = os.environ.get("RFEM_INTROSPECTION_OUT", "rfem6_api_map.txt")

with open(caminho_arquivo, "w", encoding="utf-8") as f:
    f.write("--- OBJETOS E MÓDULOS GLOBAIS DO RFEM 6 ---\n")
    for item in dir():
        if not item.startswith("_"):
            f.write(f"{item} -> {type(eval(item))}\n")

    f.write("\n--- MÉTODOS DO OBJETO 'nodes' ---\n")
    for m in dir(nodes):
        if not m.startswith("_"):
            f.write(f"{m}\n")
