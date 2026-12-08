"""Apply the narrowly scoped M9 tele kind-6 value-32 route gates."""


def prepare(original):
    import json

    marker = "const nativeColor=new CModule("
    start = original.index(marker) + len(marker)
    code, size = json.JSONDecoder().raw_decode(original[start:])

    old_c = "for (i = 5; i < n; i++) if (m[i].value) return 0;"
    new_c = (
        "for (i = 5; i < n; i++) if (m[i].value && "
        "!(i == 6 && profile == 7 && m[i].value == 32)) return 0;"
    )
    if code.count(old_c) != 1:
        raise ValueError("frozen embedded C route gate did not match exactly once")
    revised = code.replace(old_c, new_c)
    candidate = original[:start] + json.dumps(revised) + original[start + size :]

    old_js = "modes.slice(5).some(([,value])=>value!==0)"
    new_js = (
        "modes.slice(5).some(([,value],i)=>value!==0&&"
        "!(i===1&&modes[3][1]===7&&value===32))"
    )
    if candidate.count(old_js) != 1:
        raise ValueError("frozen JavaScript route gate did not match exactly once")
    return candidate.replace(old_js, new_js)
