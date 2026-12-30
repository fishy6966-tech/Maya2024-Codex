"""Interpret a small, explicit subset of Maya requests. Never eval or exec model code here."""
from __future__ import annotations
import ast
import json
from pathlib import Path
import tempfile

PREF = Path(__file__).resolve().parents[1] / "routine.json"


MODES = {"ask": "逐次确认", "routine": "默认权限", "full": "完全访问"}


def permission():
    try:
        value = json.loads(PREF.read_text(encoding="utf8"))
        if "mode" in value:
            return value["mode"] if value["mode"] in MODES else "ask"
        return "routine" if value["enabled"] is True else "ask"
    except (OSError, TypeError, ValueError, KeyError):
        return "ask"


def persist(mode):
    if mode not in MODES:
        raise ValueError("无效的权限模式")
    with tempfile.NamedTemporaryFile("w", dir=PREF.parent, encoding="utf8", delete=False) as f:
        json.dump({"mode":mode, "enabled":mode == "routine"}, f)
    tmp = Path(f.name)
    try:
        tmp.replace(PREF)
    finally:
        tmp.unlink(missing_ok=True)


class Manual(Exception):
    """The complete script should go through the existing approval flow."""


def check(test):
    if not test:
        raise Manual()


READ = {
    "ls": "sl selection long l type exactType et objectsOnly o dag dagObjects tr transforms "
          "assemblies ap geometry g cameras ca lights lt visible v shapes s ni noIntermediate "
          "orderedSelection os uuid materials mat dependencyNodes dep defaultNodes dn",
    "objExists": "", "nodeType": "i inherited", "objectType": "isType isAType",
    "listRelatives": "s shapes children c p parent ad allDescendents allParents ap ni noIntermediate "
                     "type f fullPath path pa",
    "listConnections": "plugs p source s destination d type connections c skipConversionNodes scn",
    "polyEvaluate": "v vertex e edge f face t triangle s shell a area wa worldArea uv uvcoord "
                    "boundingBox b boundingBox2d b2 vertexComponent vc faceComponent fc edgeComponent ec",
    "polyInfo": "nonManifoldEdges nme nonManifoldVertices nmv laminaFaces lf invalidEdges ie "
                "invalidVertices iv faceNormals fn",
    "exactWorldBoundingBox": "ignoreInvisible ii calculateExactly ce",
    "pointPosition": "world w local l",
    "about": "version v apiVersion api",
    "currentTime": "q query", "currentUnit": "q query linear l angle a time t",
    "upAxis": "q query axis ax", "playbackOptions": "q query minTime min maxTime max "
                 "animationStartTime ast animationEndTime aet by framesPerSecond fps",
    "keyframe": "q query time t timeChange tc valueChange vc keyframeCount kc name n "
                "selected sl attribute at index iv indexValue",
    "listAttr": "k keyable cb channelBox userDefined ud visible v settable se scalar s",
}
QUERY_ONLY = {"currentTime","currentUnit","upAxis","playbackOptions","keyframe"}
BASE = "name n constructionHistory ch axis ax createUVs cuv "
TRANSFORM = "absolute a relative r objectSpace os worldSpace ws pivot p centerPivot cp "
EDIT = {
    "polyCube": BASE + "width w height h depth d subdivisionsX sx subdivisionsY sy subdivisionsZ sz",
    "polySphere": BASE + "radius r subdivisionsX sx subdivisionsY sy",
    "polyCylinder": BASE + "radius r height h subdivisionsX sx subdivisionsY sy subdivisionsZ sz roundCap rc",
    "polyCone": BASE + "radius r height h subdivisionsX sx subdivisionsY sy subdivisionsZ sz",
    "polyTorus": BASE + "radius r sectionRadius sr subdivisionsX sx subdivisionsY sy",
    "polyPlane": BASE + "width w height h subdivisionsX sx subdivisionsY sy",
    "spaceLocator": "name n position p",
    "move": TRANSFORM + "worldSpaceDistance wd localSpace ls rotatePivotRelative rpr",
    "rotate": TRANSFORM + "forceOrderXYZ fo euler eu",
    "scale": TRANSFORM + "scaleXYZ xyz",
    "select": "r replace clear cl add a deselect d toggle t noExpand ne",
    "group": "empty em world w parent p name n",
    "rename": "ignoreShape is",
    "directionalLight": "name n color rgb intensity i rotation rot",
    "pointLight": "name n color rgb intensity i position p",
    "ambientLight": "name n color rgb intensity i",
    "xform": "q query translation t rotation ro scale s matrix m absolute a relative r "
             "objectSpace os worldSpace ws centerPivots cp pivots piv boundingBox bb rotatePivot rp",
    "setAttr": "", "getAttr": "type typ lock l keyable k settable se",
}
# String attributes, callbacks, paths, connections and arbitrary node types are excluded.
CHANNELS = set("tx ty tz rx ry rz sx sy sz v translate rotate scale visibility intensity color "
               "translateX translateY translateZ rotateX rotateY rotateZ scaleX scaleY scaleZ "
               "colorR colorG colorB".split())
FLAGS = {name:set(flags.split()) for name,flags in {**READ, **EDIT}.items()}
LIMIT_FLAGS = {"sx","sy","sz","subdivisionsX","subdivisionsY","subdivisionsZ"}
PURE = {"print","len","str","round","abs"}


class Plan:
    def __init__(self, text):
        self.writes = False
        self.calls = []
        self.names = set()
        self.lines = ast.parse(text).body
        check(0 < len(self.lines) <= 100)
        check(sum(1 for _ in ast.walk(ast.Module(body=self.lines,type_ignores=[]))) < 1800)
        for line in self.lines:
            if isinstance(line, ast.Import):
                check(len(line.names)==1 and line.names[0].name=="maya.cmds" and line.names[0].asname=="cmds")
                continue
            if isinstance(line, ast.ImportFrom):
                check(line.module=="maya" and line.level==0 and len(line.names)==1 and
                      line.names[0].name=="cmds" and line.names[0].asname in (None,"cmds"))
                continue
            check(isinstance(line,(ast.Assign,ast.Expr)))
            self.validate(line.value)
            if isinstance(line,ast.Assign):
                check(len(line.targets)==1 and isinstance(line.targets[0],ast.Name))
                target = line.targets[0].id
                check(target != "cmds" and target not in PURE and not target.startswith("_"))
                self.names.add(target)
        check(0 < len(self.calls) <= 60)

    def validate(self, n):
        if isinstance(n,ast.Constant):
            v=n.value
            if type(v) in (int,float):
                check(-1e6 <= v <= 1e6)
            else:
                check(type(v) in (bool,type(None)) or (type(v) is str and len(v)<=512))
        elif isinstance(n,ast.Name):
            check(n.id in self.names)
        elif isinstance(n,(ast.List,ast.Tuple)):
            check(len(n.elts)<=64)
            for child in n.elts:
                self.validate(child)
        elif isinstance(n,ast.Dict):
            for k,v in zip(n.keys,n.values):
                check(isinstance(k,ast.Constant) and type(k.value) is str)
                self.validate(v)
        elif isinstance(n,ast.UnaryOp):
            check(isinstance(n.op,(ast.UAdd,ast.USub)))
            self.validate(n.operand)
        elif isinstance(n,ast.Subscript):
            self.validate(n.value)
            check(isinstance(n.slice,ast.Constant) and type(n.slice.value) in (int,str))
        elif isinstance(n,ast.BinOp):
            check(isinstance(n.op,(ast.Add,ast.Sub,ast.Mult,ast.Div)))
            self.validate(n.left)
            self.validate(n.right)
        elif isinstance(n,ast.BoolOp):
            check(isinstance(n.op,ast.Or) and len(n.values)==2 and
                  isinstance(n.values[1],ast.List) and not n.values[1].elts)
            self.validate(n.values[0])
        elif isinstance(n,ast.Call):
            for a in n.args:
                self.validate(a)
            if isinstance(n.func,ast.Name):
                check(n.func.id in PURE and not n.keywords)
                return
            check(isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name)
                  and n.func.value.id=="cmds")
            fn=n.func.attr
            check(fn in FLAGS)
            kw={k.arg:k.value for k in n.keywords}
            check(len(kw)==len(n.keywords) and kw.keys()<=FLAGS[fn])
            query = [v for k,v in kw.items() if k in ("query","q")]
            if fn in QUERY_ONLY or query:
                check(len(query)==1 and isinstance(query[0],ast.Constant) and query[0].value is True)
                if fn in ("currentTime","currentUnit","upAxis","playbackOptions"):
                    check(not n.args)
            for k,v in kw.items():
                self.validate(v)
                if fn.startswith("poly") and k in LIMIT_FLAGS:
                    check(isinstance(v,ast.Constant) and type(v.value) is int and 1<=v.value<=96)
            if fn=="group":
                check(not n.args and any(k in ("empty","em") and isinstance(v,ast.Constant)
                                         and v.value is True for k,v in kw.items()))
            if fn=="rename":
                check(len(n.args)==2)
            if fn in ("move","rotate","scale"):
                check(len(n.args)>=4)
            if fn=="xform" and not query:
                check(len(n.args)==1)
            if fn in ("getAttr","setAttr"):
                check(len(n.args)>=1)
                arg=n.args[0]
                if isinstance(arg,ast.BinOp) and isinstance(arg.op,ast.Add):
                    arg=arg.right
                check(isinstance(arg,ast.Constant) and type(arg.value) is str and "." in arg.value
                      and arg.value.rsplit(".",1)[1] in CHANNELS)
                if fn=="setAttr":
                    check(len(n.args) in (2,4))
            if fn in EDIT and fn!="getAttr" and not query:
                self.writes=True
            self.calls.append(fn)
        else:
            raise Manual()

    def run(self, cmds, *, chunk_name="Maya Codex"):
        # Every command was checked before entering this method. No Python
        # expression is compiled or passed to eval/exec. Keep the runtime data plain.
        env={}
        output=[]
        budget=[32000]
        def emit(text):
            value=str(text)[:budget[0]]
            if value:
                output.append(value)
                budget[0]-=len(value)
        def bounded(v):
            # Cap user-composed collections before expansion or string conversion.
            to_visit=[v]
            count=0
            while to_visit:
                item=to_visit.pop()
                if type(item) in (list,tuple,dict):
                    count+=len(item)
                    if count>4096:
                        raise ValueError("结果过多，请减少查询范围")
                    to_visit.extend(item.values() if type(item)==dict else item)
                elif isinstance(item,str):
                    count+=len(item)//32
            return v
        def value(n):
            if isinstance(n,ast.Constant):
                return n.value
            if isinstance(n,ast.Name):
                return env[n.id]
            if isinstance(n,(ast.List,ast.Tuple)):
                return bounded([value(i) for i in n.elts])
            if isinstance(n,ast.Dict):
                return bounded({k.value:value(v) for k,v in zip(n.keys,n.values)})
            if isinstance(n,ast.Subscript):
                return value(n.value)[n.slice.value]
            if isinstance(n,ast.BoolOp):
                return value(n.values[0]) or []
            if isinstance(n,ast.UnaryOp):
                a=value(n.operand)
                if type(a) not in (int,float):
                    raise ValueError("仅支持数字的正负号")
                return -a if isinstance(n.op,ast.USub) else +a
            if isinstance(n,ast.BinOp):
                a,b=value(n.left),value(n.right)
                if isinstance(n.op,ast.Add) and type(a) is type(b) is str and len(a)+len(b)<=512:
                    return a+b
                if type(a) not in (int,float) or type(b) not in (int,float):
                    raise ValueError("不支持的运算类型")
                num={ast.Add:lambda:a+b,ast.Sub:lambda:a-b,ast.Mult:lambda:a*b,ast.Div:lambda:a/b}[type(n.op)]()
                if not (-1e6<=num<=1e6):
                    raise ValueError("超出数值范围")
                return num
            args=[value(a) for a in n.args]
            if isinstance(n.func,ast.Name):
                if n.func.id=="print":
                    emit(" ".join(str(v)[:16000] for v in args))
                    return None
                return {"len":len,"round":round,"abs":abs,"str":str}[n.func.id](*args)
            name=n.func.attr
            kw={k.arg:value(k.value) for k in n.keywords}
            if name in EDIT:
                if any(type(arg) is str and (arg.startswith("-") or any(c in arg for c in "*?;\n\r")) for arg in args):
                    raise ValueError("请使用明确的对象名称")
            if name in ("getAttr","setAttr"):
                if type(args[0]) is not str or args[0].rsplit(".",1)[-1] not in CHANNELS:
                    raise ValueError("不支持的属性")
                if name=="setAttr" and any(type(v) not in (int,float,bool) for v in args[1:]):
                    raise ValueError("只可设置数值属性")
            return getattr(cmds,name)(*args,**kw)

        if self.writes:
            cmds.undoInfo(openChunk=True,chunkName=chunk_name)
        try:
            for line in self.lines:
                if isinstance(line,ast.Assign):
                    env[line.targets[0].id]=value(line.value)
                elif isinstance(line,ast.Expr):
                    result=value(line.value)
                    if line is self.lines[-1] and result is not None:
                        emit(result)
        finally:
            if self.writes:
                cmds.undoInfo(closeChunk=True)
        return "\n".join(output)[:16000] or "已完成"


def prepare(code):
    try:
        return Plan(code)
    except (Manual, SyntaxError, ValueError, RecursionError, OverflowError):
        return None


def undo_enabled():
    import maya.cmds as cmds
    return bool(cmds.undoInfo(q=True,state=True))


def run(plan, *, chunk_name="Maya Codex"):
    import maya.cmds as cmds
    return plan.run(cmds, chunk_name=chunk_name)
