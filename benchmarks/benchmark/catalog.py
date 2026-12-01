from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Challenge:
    id: str
    category: str
    title: str
    prompt: str
    function_name: str | None = None
    harness: str | None = None
    tools: tuple[dict, ...] = ()
    max_corrections: int = 0
    criteria_version: str = "1.0.0"


CODE_PREAMBLE = """Return exactly one Python code block and no prose. Use only the Python standard library. Define the requested function with exactly the stated name and signature."""


def _code(id: str, category: str, title: str, task: str, function: str, harness: str, *, corrections: int = 0) -> Challenge:
    return Challenge(id, category, title, f"{CODE_PREAMBLE}\n\n{task}", function, harness, max_corrections=corrections)


def catalog() -> dict[str, Challenge]:
    c: list[Challenge] = []
    c.append(_code("A1", "math", "round half down", "Implement round_half_down(value: Fraction) -> int using exact arithmetic only. Domain: non-negative fractions. Round nearest integer, with exact .5 ties down. Public examples: Fraction(1,2)->0, Fraction(3,2)->1, Fraction(7,2)->3, Fraction(9,2)->4, Fraction(49,100)->0, Fraction(51,100)->1, Fraction(451,100)->5, Fraction(5,1)->5.", "round_half_down", """from fractions import Fraction\nfrom solution import round_half_down\ncases=[(Fraction(1,2),0),(Fraction(3,2),1),(Fraction(7,2),3),(Fraction(9,2),4),(Fraction(49,100),0),(Fraction(51,100),1),(Fraction(451,100),5),(Fraction(5),5),(Fraction(0),0),(Fraction(499,100),5),(Fraction(501,100),5)]\nfor x,w in cases: assert round_half_down(x)==w,(x,round_half_down(x),w)\nfor d in range(1,97):\n for n in range(0,500):\n  x=Fraction(n,d); q,r=divmod(x.numerator,x.denominator); w=q+(1 if 2*r>x.denominator else 0); assert round_half_down(x)==w,(x,round_half_down(x),w)\n"""))
    c.append(_code("A2", "math", "floor division", "Implement floor_divide(a: int, b: int) -> int. Raise ZeroDivisionError for b=0. It must be mathematical floor division, including negative inputs.", "floor_divide", """from solution import floor_divide\nfor a,b in [(7,3),(-7,3),(7,-3),(-7,-3),(0,4),(1,-2),(-1,2)]: assert floor_divide(a,b)==a//b\ntry: floor_divide(1,0)\nexcept ZeroDivisionError: pass\nelse: raise AssertionError('no ZeroDivisionError')\n"""))
    c.append(_code("A3", "math", "rational arithmetic", "Implement add_fractions(values: list[Fraction]) -> Fraction using exact arithmetic.", "add_fractions", """from fractions import Fraction\nfrom solution import add_fractions\nassert add_fractions([])==Fraction(0)\nassert add_fractions([Fraction(1,3),Fraction(1,6)])==Fraction(1,2)\nassert add_fractions([Fraction(-5,7),Fraction(2,7),Fraction(3,7)])==0\n"""))
    c.append(_code("A4", "math", "sequential rounding", "Implement sequential_discount(cents: int, discounts: list[int]) -> int. Apply each integer percentage discount in order; after each step round half up to cents using integer arithmetic. cents is non-negative.", "sequential_discount", """from solution import sequential_discount\ndef ref(c,ds):\n for d in ds: c=(c*(100-d)+50)//100\n return c\nfor c,ds in [(100,[10,10]),(5,[50]),(199,[33,33,33]),(0,[10])]: assert sequential_discount(c,ds)==ref(c,ds)\n"""))
    c.append(_code("A5", "math", "percentage", "Implement percentage_change(old: int, new: int) -> Fraction. Return (new-old)/old exactly; raise ValueError when old is zero.", "percentage_change", """from fractions import Fraction\nfrom solution import percentage_change\nassert percentage_change(100,125)==Fraction(1,4)\nassert percentage_change(80,60)==Fraction(-1,4)\ntry: percentage_change(0,1)\nexcept ValueError: pass\nelse: raise AssertionError()\n"""))
    c.append(_code("B1", "programming", "interval validation", "Implement valid_interval(start: int, end: int, lower: int, upper: int) -> bool. Intervals are inclusive and valid only when lower <= start <= end <= upper.", "valid_interval", """from solution import valid_interval\nfor x,w in [((1,1,1,1),True),((0,1,1,3),False),((1,4,1,3),False),((3,2,1,3),False),((1,3,1,3),True)]: assert valid_interval(*x)==w\n"""))
    c.append(_code("B2", "programming", "record grouping", "Implement group_records(records: list[dict]) -> dict[str, list[int]]. Each record has string key and integer value. Group values by key preserving input order; do not mutate records.", "group_records", """from solution import group_records\nr=[{'key':'b','value':2},{'key':'a','value':1},{'key':'b','value':3}]; original=[x.copy() for x in r]\nassert group_records(r)=={'b':[2,3],'a':[1]}\nassert r==original\n"""))
    c.append(_code("B3", "programming", "state machine", "Implement accepts(events: list[str]) -> bool. Initial state IDLE; start moves IDLE->RUNNING; pause RUNNING->PAUSED; resume PAUSED->RUNNING; stop RUNNING or PAUSED->IDLE. Any invalid transition returns False immediately; return True only if every event is valid.", "accepts", """from solution import accepts\nfor e,w in [([],True),(['start','pause','resume','stop'],True),(['pause'],False),(['start','start'],False),(['start','stop','resume'],False)]: assert accepts(e)==w\n"""))
    c.append(_code("B4", "programming", "dependencies", "Implement resolve_dependencies(graph: dict[str,list[str]]) -> list[str]. Return a deterministic topological order: dependencies before dependents; ties lexicographically. Raise ValueError on cycles or unknown dependency.", "resolve_dependencies", """from solution import resolve_dependencies\nassert resolve_dependencies({'a':['b','c'],'b':['d'],'c':['d'],'d':[]})==['d','b','c','a']\nfor g in ({'a':['a']},{'a':['x']}):\n try: resolve_dependencies(g)\n except ValueError: pass\n else: raise AssertionError(g)\n"""))
    c.append(_code("B5", "programming", "LRU cache", "Implement lru_trace(capacity: int, operations: list[tuple]) -> list[object]. Operations are ('put', key, value) and ('get', key). Return get results in order, using None for missing; access updates recency. Raise ValueError if capacity < 1.", "lru_trace", """from solution import lru_trace\nassert lru_trace(2,[('put','a',1),('put','b',2),('get','a'),('put','c',3),('get','b'),('get','a'),('get','c')])==[1,None,1,3]\ntry: lru_trace(0,[])\nexcept ValueError: pass\nelse: raise AssertionError()\n"""))
    debug = [
        ("C1","off by one","def take(xs, n):\n    return xs[:n-1]\n","take", """from solution import take\nassert take([1,2,3],0)==[]\nassert take([1,2,3],2)==[1,2]\nassert take([1,2,3],5)==[1,2,3]\n"""),
        ("C2","half-down regression","from fractions import Fraction\nimport math\ndef round_half_down(value):\n    return math.floor(value - Fraction(1,2)) + 1\n","round_half_down", """from fractions import Fraction\nfrom solution import round_half_down\nassert round_half_down(Fraction(1,2))==0\nassert round_half_down(Fraction(3,2))==1\nassert round_half_down(Fraction(51,100))==1\n"""),
        ("C3","mutability","def append_tag(tags, tag):\n    tags.append(tag)\n    return tags\n","append_tag", """from solution import append_tag\na=['x']; out=append_tag(a,'y'); assert out==['x','y']; assert a==['x']\n"""),
        ("C4","boolean logic","def is_adult(age, consent):\n    return age >= 18 or consent\n","is_adult", """from solution import is_adult\nassert is_adult(18,False) is True\nassert is_adult(17,True) is False\nassert is_adult(17,False) is False\n"""),
        ("C5","exceptions","def parse_positive(text):\n    try:\n        return int(text)\n    except Exception:\n        return 0\n","parse_positive", """from solution import parse_positive\nassert parse_positive('7')==7\nfor x in ['0','-1','x']:\n try: parse_positive(x)\n except ValueError: pass\n else: raise AssertionError(x)\n""")]
    for ident,title,broken,fn,harness in debug:
        c.append(_code(ident,"debug",title,f"The following implementation is wrong:\n```python\n{broken}```\nEvidence: a deterministic test fails. Diagnose the defect in a Python comment at the top, then return a corrected implementation. Do not blame Python, bytecode caches, or libraries without direct evidence.",fn,harness))
    for n, base in enumerate(["B1","B2","B3","B4","B5"],1):
        source=c[[x.id for x in c].index(base)]
        c.append(Challenge(f"D{n}","self_correction",f"correction based on {base}",source.prompt+"\n\nThis is a correction task. First response may be followed by the exact failed assertion; revise only after evidence.",source.function_name,source.harness,max_corrections=2))
    tools=(
        {"type":"function","function":{"name":"lookup_status","description":"Get status for a known item.","parameters":{"type":"object","properties":{"item_id":{"type":"string"}},"required":["item_id"],"additionalProperties":False}}},
        {"type":"function","function":{"name":"list_items","description":"List deterministic item ids.","parameters":{"type":"object","properties":{},"additionalProperties":False}}},
        {"type":"function","function":{"name":"sum_values","description":"Sum integer values.","parameters":{"type":"object","properties":{"values":{"type":"array","items":{"type":"integer"}}},"required":["values"],"additionalProperties":False}}},
    )
    tool_prompts=[
        "Use lookup_status to report the status of alpha.",
        "Use sum_values to calculate the sum of 19, 23, and 8.",
        "First list the items, then look up the status of the only item whose status is blocked. Report its id.",
        "Call lookup_status for unknown. If it returns an error, recover by listing items and report the status of alpha.",
        "List items, look up each item, then use sum_values to report the sum of values belonging only to active items.",
    ]
    for n,p in enumerate(tool_prompts,1): c.append(Challenge(f"E{n}","tools",f"tool workflow {n}",p,tools=tools))
    assert len(c)==25
    return {x.id:x for x in c}


PRELIMINARY_IDS = ("A1","A3","B1","B4","C1","C2","D1","D4","E1","E4")
TUNING_SCREEN_IDS = ("A2","A5","B3","B5","C2","C5","D2","D5","E3","E5")
TUNING_HOLDOUT_IDS = ("A4","B2","C3","D3","E2")
