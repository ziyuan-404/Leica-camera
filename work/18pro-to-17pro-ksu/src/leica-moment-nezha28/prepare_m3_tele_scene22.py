"""Keep the real M3 high-zoom scene in the existing private tele tuning query."""
import json


def prepare(original):
    start = original.index('const nativeColor=new CModule(') + len('const nativeColor=new CModule(')
    code, size = json.JSONDecoder().raw_decode(original[start:])
    old = '(m[4].value != 0 && m[4].value != 7)'
    new = '(m[4].value != 0 && m[4].value != 7 && !(profile == 8 && m[4].value == 22))'
    assert code.count(old) == 1
    revised = code.replace(old, new)
    result = original[:start] + json.dumps(revised) + original[start + size:]
    old_js = '![0,7].includes(modes[4][1])'
    new_js = '(![0,7].includes(modes[4][1])&&!(modes[3][1]===8&&modes[4][1]===22))'
    assert result.count(old_js) == 1
    result = result.replace(old_js, new_js)
    # No scene substitution: only the already verified private sensor binning map changes bytes.
    old_cases, new_cases = 'const scene of [0,7,9]', 'const scene of [0,7,9,22]'
    assert result.count(old_cases) == 1
    result = result.replace(old_cases, new_cases)
    return result, revised
