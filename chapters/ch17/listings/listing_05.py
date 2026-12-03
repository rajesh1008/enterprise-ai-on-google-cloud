def orient_by_template(client, m, portrait=True):
    im = Image.open(IMG / m["file"])
    if (im.width > im.height) != portrait:          # deterministic trigger
        return png(m["file"]), {"triggered": False}
    cands = {"A": im.rotate(-90, expand=True), "B": im.rotate(90, expand=True)}
    # ... both thumbnails in one request; schema {"upright": "A" | "B" | "neither"}
    return chosen_bytes, {"triggered": True, "pick": pick}
