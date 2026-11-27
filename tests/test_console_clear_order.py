"""Tarea 218: Limpiar funcional y consola con lo más nuevo arriba."""
import re, subprocess, pathlib, shutil, pytest

JS = pathlib.Path(__file__).resolve().parents[1] / "app/static/js/app.js"

@pytest.mark.skipif(shutil.which("node") is None, reason="node no disponible")
def test_clear_and_newest_first():
    src = JS.read_text(encoding="utf-8")
    a = src.index("const consoleClearMarks"); b = src.index("function clearConsoleView")
    harness = """
const state={consoleFilter:'runner',telemetry:{robot:{runner:{history:['a','b','c']}},esios:{logs:['x','y']}}};
let rendered=null; function renderConsoleTerminal(){ const f=state.consoleFilter;
 const raw=f==='esios'?state.telemetry.esios.logs:state.telemetry.robot.runner.history;
 rendered=applyConsoleClearMark(f,raw.slice()).slice(-30).reverse(); }
""" + src[a:b] + """
renderConsoleTerminal(); if(rendered.join()!=='c,b,a') throw 'orden '+rendered;
clearActivityTerminal(); if(rendered.length!==0) throw 'limpiar '+rendered;
state.telemetry.robot.runner.history.push('d'); renderConsoleTerminal(); if(rendered.join()!=='d') throw 'nuevo '+rendered;
state.consoleFilter='esios'; renderConsoleTerminal(); if(rendered.join()!=='y,x') throw 'esios '+rendered;
clearActivityTerminal(); state.telemetry.esios.logs.push('z'); renderConsoleTerminal(); if(rendered.join()!=='z') throw 'esios2';
console.log('OK');
"""
    r = subprocess.run(["node", "-e", harness], capture_output=True, text=True)
    assert r.returncode == 0 and "OK" in r.stdout, r.stderr

def test_render_uses_reverse():
    src = JS.read_text(encoding="utf-8")
    assert ".reverse()" in src and "scrollTop = 0" in src
