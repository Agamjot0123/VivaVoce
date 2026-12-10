from app.domain.viva.symbols import extract_symbols

PY = '''import os


class Queue:
    def __init__(self):
        self.items = []

    async def push(self, x):
        self.items.append(x)


@router.post("/orders")
def create_order(order, db):
    return 1


def helper():
    pass
'''


def by_name(syms):
    return {s["name"]: s for s in syms}


def test_python_def_class_route_and_end_rule():
    s = by_name(extract_symbols(PY, "python"))
    assert s["Queue"]["kind"] == "class" and s["Queue"]["start"] == 4
    assert s["Queue"]["end"] == 9                     # before next symbol at same/lower indent (the route), blanks trimmed
    assert s["__init__"]["start"] == 5 and s["__init__"]["end"] == 6
    assert s["push"]["start"] == 8
    route = s["/orders"]
    assert route["kind"] == "route" and route["function"] == "create_order"   # D26 merge
    assert route["start"] == 12 and route["end"] == 14
    assert "create_order" not in s
    assert s["helper"]["start"] == 17


TS = '''export async function loadMenu(id: string) {
  return fetch(`/menu/${id}`)
}
const placeOrder = async (cart) => {
  return 1
}
class Board {}
router.get('/tokens/:id', handler)
'''


def test_typescript_function_arrow_class_route():
    s = by_name(extract_symbols(TS, "typescript"))
    assert s["loadMenu"]["kind"] == "function" and s["loadMenu"]["start"] == 1
    assert s["placeOrder"]["kind"] == "function" and s["placeOrder"]["start"] == 4
    assert s["Board"]["kind"] == "class"
    assert s["/tokens/:id"]["kind"] == "route"


JAVA = '''public class OrderController {
    @PostMapping("/orders")
    public Order create(Order o) {
        if (o == null) {
            return null;
        }
        return o;
    }
}
'''


def test_java_method_and_mapping():
    s = by_name(extract_symbols(JAVA, "java"))
    assert s["OrderController"]["kind"] == "class"
    assert s["/orders"]["kind"] == "route"
    assert s["create"]["kind"] == "function"
    assert "if" not in s


GO = '''package main

func (s *Server) Handle(w http.ResponseWriter) {
}

func main() {
}
'''


def test_go_func_with_receiver():
    s = by_name(extract_symbols(GO, "go"))
    assert s["Handle"]["start"] == 3
    assert s["main"]["start"] == 6


def test_end_capped_at_60_lines():
    body = "def long():\n" + "".join(f"    x{i} = {i}\n" for i in range(100))
    s = extract_symbols(body, "python")[0]
    assert s["end"] == s["start"] + 60


def test_unknown_language():
    assert extract_symbols("whatever", None) == []


TS_NESTED = '''export default function Board() {
  const refresh = async () => {
    await load()
  }
  const add = (id: number) => setCart((c) => ({ ...c, [id]: 1 }))
  const text = (e as Error).message
  return null
}
export async function placeOrder(body: {
  phone: string
}): Promise<void> {
  return
}
'''


def test_brace_languages_end_at_matching_brace():          # D39
    s = by_name(extract_symbols(TS_NESTED, "typescript"))
    assert (s["Board"]["start"], s["Board"]["end"]) == (1, 8)
    assert (s["refresh"]["start"], s["refresh"]["end"]) == (2, 4)
    assert s["add"]["end"] == 5 and s["text"]["end"] == 6     # one-liners stay one line
    assert (s["placeOrder"]["start"], s["placeOrder"]["end"]) == (9, 13)
