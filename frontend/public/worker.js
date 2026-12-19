// Each worker gets its own Python process memory and virtual filesystem.
const boot = async () => {
  importScripts('runtime/pyodide.js')
  const [py, files] = await Promise.all([
    loadPyodide({indexURL: new URL('runtime/', self.location.href).href}),
    fetch('bundle.json').then(response => response.json())
  ])
  py.FS.mkdirTree('/demo/data')
  for (const [name, contents] of Object.entries(files)) {
    py.FS.writeFile('/demo/' + name, contents)
  }
  py.runPython(`
import sys, json
sys.path.insert(0, '/demo')
import actions, tools, scheduling, faqs
from core import State, TOOLS, ToolError, call
state = State()

def invoke(name, payload):
    try:
        if name == 'reset':
            state.reset()
            result = {}
        elif name == 'catalogue':
            return json.dumps([spec for spec, _ in TOOLS.values()])
        else:
            result = call(state, name, json.loads(payload))
        return json.dumps(dict(ok=True, data=result))
    except ToolError as exc:
        return json.dumps(dict(ok=False, error=exc.error))
`)
  const people = []
  for (const [group, role] of [['parents','parent'],['students','teen'],['coaches','coach']]) {
    for (const p of JSON.parse(files['data/'+group+'.json'])) {
      people.push({id:p[role==='teen'?'student_id':role+'_id'], name:p.name.trim(), role})
    }
  }
  const invoke = py.globals.get('invoke')
  self.onmessage = ({data:{id,name,body}}) => {
    try {
      self.postMessage({id, result:JSON.parse(invoke(name, JSON.stringify(body)))})
    } catch {
      self.postMessage({id, error:'The tool could not run. Reload to start a fresh demo.'})
    }
  }
  self.postMessage({people, specs:JSON.parse(invoke('catalogue','{}'))})
}
boot().catch(error => { console.error(error); self.postMessage({error:'The Python runtime could not load.'}) })
