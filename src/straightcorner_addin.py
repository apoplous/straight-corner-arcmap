"""Straight Corner v2.0 - ArcMap 10.1 Python add-in.

Vertex 1 = inner vertex, vertex 2 = corner vertex, A = the other neighbour of 1.
All tools move vertex 2 so that A-1-2 is one straight line.
"""
import os
import time
import traceback
import tempfile

VERSION = "2.8"


def _log(msg):
    try:
        path = os.path.join(os.environ.get("TEMP", "."), "straightcorner_log.txt")
        with open(path, "a") as f:
            f.write(time.strftime("%H:%M:%S ") + msg + "\n")
    except Exception:
        pass


_log("module executing, version " + VERSION)
try:
    import arcpy
    import pythonaddins
except Exception:
    _log("import failed: " + traceback.format_exc())
    raise
_log("imports ok")

TITLE = "Straight Corner"
GUIDE_NAME = "Straight Corner guide"
GUIDE_FILE = "straightcorner_guide.shp"
MAX_RATIO = 3.0          # auto mode: use intersection only if it moves vertex 2 at most 3x the minimal move
_state = {"target": u"", "combo": None}


class UserError(Exception):
    """Problem the user can fix; args[0] is the (unicode) message."""
    pass


# ------------------------------------------------------------------ geometry
def dist(p, q):
    return ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** 0.5


def unit(a, b):
    d = dist(a, b)
    if d == 0:
        return None
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


def project_point(p, a, b):
    """Orthogonal projection of p onto line a-b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    if l2 == 0:
        return None
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2
    return (a[0] + t * dx, a[1] + t * dy)


def intersect_lines(a, b, c, d):
    """Intersection of lines a-b and c-d, None if (almost) parallel."""
    rx, ry = b[0] - a[0], b[1] - a[1]
    sx, sy = d[0] - c[0], d[1] - c[1]
    den = rx * sy - ry * sx
    scale = (rx * rx + ry * ry) ** 0.5 * (sx * sx + sy * sy) ** 0.5
    if scale == 0 or abs(den) < 1e-6 * scale:
        return None
    t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / den
    return (a[0] + t * rx, a[1] + t * ry)


def side_of(p, a, p1):
    """> 0 when p lies beyond p1 in the direction a -> p1."""
    return (p[0] - p1[0]) * (p1[0] - a[0]) + (p[1] - p1[1]) * (p1[1] - a[1])


def neighbours(ring, i1, i2):
    """Returns (ia, ib): A (other neighbour of 1) and B (other neighbour of 2)."""
    n = len(ring)
    if n < 4:
        raise UserError(u"Το περίγραμμα έχει πολύ λίγα σημεία.")
    if i1 == i2:
        raise UserError(u"Διάλεξε δύο διαφορετικά σημεία.")
    if i2 == (i1 + 1) % n:
        return (i1 - 1) % n, (i2 + 1) % n
    if i2 == (i1 - 1) % n:
        return (i1 + 1) % n, (i2 - 1) % n
    raise UserError(u"Τα δύο σημεία δεν είναι διαδοχικά στο πολύγωνο. Πάτησε πρώτα το "
                    u"εσωτερικό σημείο (1) και μετά το γωνιακό (2), χωρίς άλλο σημείο ανάμεσά τους.")


def _check_forward(new, a, p1):
    if side_of(new, a, p1) <= 0:
        raise UserError(u"Το νέο σημείο θα έπεφτε πίσω από το σημείο 1 (προς το Α). "
                        u"Έλεγξε ότι πάτησες πρώτα το εσωτερικό σημείο (1) και μετά το γωνιακό (2).")


def compute_auto(ring, i1, i2):
    """Intersection with the next side when sensible, else minimal move."""
    ia, ib = neighbours(ring, i1, i2)
    a, p1, p2, b = ring[ia], ring[i1], ring[i2], ring[ib]
    proj = project_point(p2, a, p1)
    if proj is None:
        raise UserError(u"Το Α και το 1 συμπίπτουν.")
    e = dist(proj, p2)
    if e < 1e-9:
        return p2
    inter = intersect_lines(a, p1, p2, b)
    if inter is not None and dist(inter, p2) <= MAX_RATIO * e and side_of(inter, a, p1) > 0:
        return inter
    _check_forward(proj, a, p1)
    return proj


def compute_slide(ring, i1, i2, click):
    ia, ib = neighbours(ring, i1, i2)
    a, p1 = ring[ia], ring[i1]
    proj = project_point(click, a, p1)
    if proj is None:
        raise UserError(u"Το Α και το 1 συμπίπτουν.")
    _check_forward(proj, a, p1)
    return proj


def parse_area(text):
    """Returns (mode, value): ('abs', area) or ('delta', change)."""
    t = text.strip().replace(" ", "").replace(u" ", "")
    if not t:
        return None
    mode = "abs"
    sign = 1.0
    if t[0] in "+-":
        mode = "delta"
        if t[0] == "-":
            sign = -1.0
        t = t[1:]
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        v = float(t)
    except ValueError:
        raise UserError(u"Δεν κατάλαβα την τιμή «%s». Γράψε αριθμό, π.χ. 1234,5 ή +2 ή -0,5." % text)
    if mode == "abs" and v <= 0:
        raise UserError(u"Το εμβαδό πρέπει να είναι θετικό.")
    return mode, sign * v


def _area_with(parts, pi, ri, vi, P, sr):
    old = parts[pi][ri][vi]
    parts[pi][ri][vi] = P
    try:
        return rings_to_geom(parts, sr).area
    finally:
        parts[pi][ri][vi] = old


def compute_area(parts, pi, ri, i1, i2, spec, sr, cur_area):
    """Slide vertex 2 along line A-1 so the polygon area gets the requested value."""
    ring = parts[pi][ri]
    ia, ib = neighbours(ring, i1, i2)
    a, p1, p2 = ring[ia], ring[i1], ring[i2]
    u = unit(a, p1)
    if u is None:
        raise UserError(u"Το Α και το 1 συμπίπτουν.")
    mode, val = spec
    target = val if mode == "abs" else cur_area + val
    if cur_area > 0 and abs(target - cur_area) > 0.25 * cur_area:
        raise UserError(u"Η αλλαγή είναι πάνω από 25%% του εμβαδού (τωρινό %.3f). Το εργαλείο "
                        u"είναι για μικροαλλαγές: δοκίμασε μικρότερο βήμα." % cur_area)
    q0 = project_point(p2, a, p1)
    a0 = _area_with(parts, pi, ri, i2, q0, sr)
    a1 = _area_with(parts, pi, ri, i2, (q0[0] + u[0], q0[1] + u[1]), sr)
    k = a1 - a0                       # area is linear in the position along the line
    if abs(k) < 1e-12:
        raise UserError(u"Το εμβαδό δεν μεταβάλλεται όταν το σημείο κινείται πάνω σε αυτή "
                        u"την ευθεία, οπότε δεν υπάρχει λύση.")
    t = (target - a0) / k
    new = (q0[0] + t * u[0], q0[1] + t * u[1])
    if side_of(new, a, p1) <= 0:
        raise UserError(u"Με αυτή την ευθεία δεν μπορεί να βγει εμβαδό %.3f "
                        u"(το σημείο θα έπεφτε πίσω από το 1)." % target)
    check = _area_with(parts, pi, ri, i2, new, sr)
    if abs(check - target) > 1e-6 * max(1.0, abs(target)):
        raise UserError(u"Δεν μπόρεσα να πετύχω με ασφάλεια το εμβαδό %.3f. "
                        u"Δοκίμασε μικρότερη αλλαγή." % target)
    return new


def compute_area_on_side(parts, pi, ri, iv, ie, spec, sr, cur_area):
    """Slide vertex iv along the line through it and its neighbour ie until the area matches."""
    ring = parts[pi][ri]
    p, n = ring[iv], ring[ie]
    u = unit(n, p)                    # from the neighbour towards the vertex
    if u is None:
        raise UserError(u"Το σημείο και ο γείτονάς του συμπίπτουν.")
    mode, val = spec
    target = val if mode == "abs" else cur_area + val
    if cur_area > 0 and abs(target - cur_area) > 0.25 * cur_area:
        raise UserError(u"Η αλλαγή είναι πάνω από 25%% του εμβαδού (τωρινό %.3f). Το εργαλείο "
                        u"είναι για μικροαλλαγές: δοκίμασε μικρότερο βήμα." % cur_area)
    a0 = _area_with(parts, pi, ri, iv, p, sr)
    a1 = _area_with(parts, pi, ri, iv, (p[0] + u[0], p[1] + u[1]), sr)
    k = a1 - a0
    if abs(k) < 1e-12:
        raise UserError(u"Το εμβαδό δεν μεταβάλλεται όταν το σημείο κινείται πάνω σε αυτή "
                        u"την ευθεία, οπότε δεν υπάρχει λύση.")
    t = (target - a0) / k
    new = (p[0] + t * u[0], p[1] + t * u[1])
    if (new[0] - n[0]) * u[0] + (new[1] - n[1]) * u[1] <= 0:
        raise UserError(u"Με αυτή την πλευρά δεν μπορεί να βγει εμβαδό %.3f "
                        u"(το σημείο θα περνούσε πίσω από το γειτονικό του)." % target)
    check = _area_with(parts, pi, ri, iv, new, sr)
    if abs(check - target) > 1e-6 * max(1.0, abs(target)):
        raise UserError(u"Δεν μπόρεσα να πετύχω με ασφάλεια το εμβαδό %.3f. "
                        u"Δοκίμασε μικρότερη αλλαγή." % target)
    return new


def _orient(a, b, c):
    v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return 0 if v == 0 else (1 if v > 0 else -1)


def _on_segment(a, b, c):
    return (min(a[0], b[0]) <= c[0] <= max(a[0], b[0])) and (min(a[1], b[1]) <= c[1] <= max(a[1], b[1]))


def segments_touch(p1, p2, p3, p4):
    """True if segments p1-p2 and p3-p4 cross or touch."""
    o1, o2, o3, o4 = _orient(p1, p2, p3), _orient(p1, p2, p4), _orient(p3, p4, p1), _orient(p3, p4, p2)
    if o1 != o2 and o3 != o4:
        return True
    return ((o1 == 0 and _on_segment(p1, p2, p3)) or (o2 == 0 and _on_segment(p1, p2, p4)) or
            (o3 == 0 and _on_segment(p3, p4, p1)) or (o4 == 0 and _on_segment(p3, p4, p2)))


def vertex_move_crosses(parts, pi, ri, iv, new):
    """True if moving vertex iv to `new` makes one of its two sides cross or touch another side."""
    ring = parts[pi][ri]
    n = len(ring)
    pts = list(ring)
    pts[iv] = new
    for e in ((iv - 1) % n, iv):                      # the two sides that moved
        a, b = pts[e], pts[(e + 1) % n]
        for pj, rings in enumerate(parts):
            for rj, r in enumerate(rings):
                m = len(r)
                rp = pts if (pj == pi and rj == ri) else r
                for f in range(m):
                    if pj == pi and rj == ri and f in (e, (e - 1) % m, (e + 1) % m):
                        continue                      # same side or direct neighbours
                    if segments_touch(a, b, rp[f], rp[(f + 1) % m]):
                        return True
    return False


def compute_area_axis(parts, pi, ri, iv, u, spec, sr, cur_area):
    """Slide vertex iv along a fixed map direction u ((0,1) = north-south, (1,0) = east-west)
    until the polygon area matches. No neighbouring side is involved."""
    ring = parts[pi][ri]
    n = len(ring)
    if n < 3:
        raise UserError(u"Το περίγραμμα έχει πολύ λίγα σημεία.")
    p = ring[iv]
    mode, val = spec
    target = val if mode == "abs" else cur_area + val
    if cur_area > 0 and abs(target - cur_area) > 0.25 * cur_area:
        raise UserError(u"Η αλλαγή είναι πάνω από 25%% του εμβαδού (τωρινό %.3f). Το εργαλείο "
                        u"είναι για μικροαλλαγές: δοκίμασε μικρότερο βήμα." % cur_area)
    a0 = _area_with(parts, pi, ri, iv, p, sr)
    a1 = _area_with(parts, pi, ri, iv, (p[0] + u[0], p[1] + u[1]), sr)
    k = a1 - a0
    if abs(k) < 1e-12:
        raise UserError(u"Το εμβαδό δεν μεταβάλλεται όταν το σημείο κινείται προς αυτή την "
                        u"κατεύθυνση (οι δύο γειτονικές του κορυφές είναι στην ίδια ευθεία με αυτήν), "
                        u"οπότε δεν υπάρχει λύση.")
    t = (target - a0) / k
    new = (p[0] + t * u[0], p[1] + t * u[1])
    if vertex_move_crosses(parts, pi, ri, iv, new):
        raise UserError(u"Για να βγει εμβαδό %.3f οι πλευρές του σημείου θα διασταυρώνονταν με άλλη "
                        u"πλευρά του πολυγώνου. Δοκίμασε μικρότερη αλλαγή ή άλλη κατεύθυνση." % target)
    check = _area_with(parts, pi, ri, iv, new, sr)
    if abs(check - target) > 1e-6 * max(1.0, abs(target)):
        raise UserError(u"Δεν μπόρεσα να πετύχω με ασφάλεια το εμβαδό %.3f. "
                        u"Δοκίμασε μικρότερη αλλαγή." % target)
    return new


# ------------------------------------------------- geometry <-> python lists
def geom_to_rings(geom):
    """[part][ring] -> list of (x, y), ring closing point removed."""
    parts = []
    for part in geom:
        rings, cur = [], []
        for pt in part:
            if pt is None:
                if cur:
                    rings.append(cur)
                    cur = []
            else:
                cur.append((pt.X, pt.Y))
        if cur:
            rings.append(cur)
        for r in rings:
            if len(r) > 1 and r[0] == r[-1]:
                r.pop()
        parts.append(rings)
    return parts


def rings_to_geom(parts, sr):
    arr = arcpy.Array()
    for rings in parts:
        part = arcpy.Array()
        for k, r in enumerate(rings):
            if k > 0:
                part.add(None)
            for (x, y) in r:
                part.add(arcpy.Point(x, y))
            part.add(arcpy.Point(r[0][0], r[0][1]))
        arr.add(part)
    return arcpy.Polygon(arr, sr)


def nearest_vertex(parts, x, y):
    best = None
    for pi, rings in enumerate(parts):
        for ri, ring in enumerate(rings):
            for vi, (vx, vy) in enumerate(ring):
                d = (vx - x) ** 2 + (vy - y) ** 2
                if best is None or d < best[0]:
                    best = (d, pi, ri, vi)
    return best[1:]


# ---------------------------------------------------------------- ArcMap I/O
def selected_polygon():
    """The single selected polygon: (layer, oid field name, oid)."""
    mxd = arcpy.mapping.MapDocument("CURRENT")
    found = []
    for lyr in arcpy.mapping.ListLayers(mxd, "", mxd.activeDataFrame):
        try:
            if lyr.isGroupLayer or not lyr.isFeatureLayer:
                continue
            d = arcpy.Describe(lyr.name)
            if d.shapeType != "Polygon":
                continue
        except Exception:
            _log("skipped layer: " + traceback.format_exc())
            continue
        fid = d.FIDSet
        if fid:
            for s in fid.split(";"):
                if s.strip():
                    found.append((lyr, d.OIDFieldName, int(s)))
    if len(found) != 1:
        raise UserError(u"Επίλεξε ακριβώς ένα πολύγωνο (βρέθηκαν %d επιλεγμένα)." % len(found))
    return found[0]


class Ctx(object):
    """The selected polygon, read once, as editable python lists."""

    def __init__(self):
        self.lyr, oidf, self.oid = selected_polygon()
        self.where = u"%s = %d" % (arcpy.AddFieldDelimiters(self.lyr.dataSource, oidf), self.oid)
        self.geom = None
        with arcpy.da.SearchCursor(self.lyr.name, ["SHAPE@"], self.where) as sc:
            for row in sc:
                self.geom = row[0]
        if self.geom is None:
            raise UserError(u"Δεν βρέθηκε η γεωμετρία του πολυγώνου.")
        self.parts = geom_to_rings(self.geom)

    def write(self):
        new_geom = rings_to_geom(self.parts, self.geom.spatialReference)
        with arcpy.da.UpdateCursor(self.lyr.name, ["SHAPE@"], self.where) as uc:
            for row in uc:
                uc.updateRow([new_geom])
        arcpy.RefreshActiveView()


# ------------------------------------------------------------- guide layer
def _guide_path():
    return os.path.join(tempfile.gettempdir(), GUIDE_FILE)


def _guide_layers():
    mxd = arcpy.mapping.MapDocument("CURRENT")
    df = mxd.activeDataFrame
    return df, arcpy.mapping.ListLayers(mxd, GUIDE_NAME, df)


def _empty_guide(path):
    with arcpy.da.UpdateCursor(path, ["SHAPE@"]) as cur:
        for row in cur:
            cur.deleteRow()


def make_guide(sr, a, p1):
    u = unit(a, p1)
    ext = max(3.0 * dist(a, p1), 50.0)
    end = (p1[0] + u[0] * ext, p1[1] + u[1] * ext)
    path = _guide_path()
    df, layers = _guide_layers()
    reuse = False
    if layers and arcpy.Exists(path):
        try:
            reuse = (arcpy.Describe(path).spatialReference.name == sr.name)
        except Exception:
            reuse = False
    if not reuse:
        for l in layers:
            arcpy.mapping.RemoveLayer(df, l)
        if arcpy.Exists(path):
            try:
                arcpy.Delete_management(path)
            except Exception:
                _log("guide delete failed: " + traceback.format_exc())
        arcpy.CreateFeatureclass_management(os.path.dirname(path), os.path.basename(path),
                                            "POLYLINE", "", "DISABLED", "DISABLED", sr)
        lyr = arcpy.mapping.Layer(path)
        lyr.name = GUIDE_NAME
        arcpy.mapping.AddLayer(df, lyr, "TOP")
    else:
        _empty_guide(path)
    line = arcpy.Polyline(arcpy.Array([arcpy.Point(a[0], a[1]), arcpy.Point(end[0], end[1])]), sr)
    with arcpy.da.InsertCursor(path, ["SHAPE@"]) as ic:
        ic.insertRow([line])
    arcpy.RefreshActiveView()
    arcpy.RefreshTOC()


# ------------------------------------------------------------------- tools
class _PickTool(object):
    extra_clicks = 0     # clicks after the two vertex clicks

    def __init__(self):
        _log("tool created: " + self.__class__.__name__)
        self.enabled = True
        self.cursor = 3
        self.shape = "NONE"
        self._picks = []

    def onDeactivate(self):
        self._picks = []

    def onMouseDownMap(self, x, y, button, shift):
        try:
            self._click(x, y, button)
        except UserError as e:
            self._picks = []
            pythonaddins.MessageBox(e.args[0], TITLE)
        except Exception:
            self._picks = []
            _log("click error: " + traceback.format_exc())
            pythonaddins.MessageBox(traceback.format_exc(), TITLE + " error")

    def _click(self, x, y, button):
        if button != 1:
            self._picks = []
            return
        ctx = Ctx()
        if len(self._picks) < 2:
            self._picks.append((ctx.oid,) + nearest_vertex(ctx.parts, x, y))
            if len(self._picks) < 2 or self.extra_clicks:
                return
        picks, self._picks = self._picks, []
        (o1, p1_, r1, i1), (o2, p2_, r2, i2) = picks
        if o1 != o2 or o1 != ctx.oid:
            raise UserError(u"Άλλαξε η επιλογή ανάμεσα στα κλικ. Ξεκίνα ξανά.")
        if (p1_, r1) != (p2_, r2):
            raise UserError(u"Τα δύο σημεία είναι σε διαφορετικό περίγραμμα.")
        self.apply(ctx, p1_, r1, i1, i2, (x, y))

    def apply(self, ctx, pi, ri, i1, i2, click):
        raise NotImplementedError


class ToolStraight(_PickTool):
    """Click vertex 1, then vertex 2. Vertex 2 is moved onto the line A-1."""

    def apply(self, ctx, pi, ri, i1, i2, click):
        ring = ctx.parts[pi][ri]
        ring[i2] = compute_auto(ring, i1, i2)
        ctx.write()


class ToolSlide(_PickTool):
    """Click vertex 1, vertex 2, then the wanted position; vertex 2 goes to its projection on A-1."""
    extra_clicks = 1

    def apply(self, ctx, pi, ri, i1, i2, click):
        ring = ctx.parts[pi][ri]
        ring[i2] = compute_slide(ring, i1, i2, click)
        ctx.write()


class ToolGuide(_PickTool):
    """Click vertex 1, then vertex 2. Creates a guide line along A-1 to snap to."""

    def apply(self, ctx, pi, ri, i1, i2, click):
        ring = ctx.parts[pi][ri]
        ia, ib = neighbours(ring, i1, i2)
        if unit(ring[ia], ring[i1]) is None:
            raise UserError(u"Το Α και το 1 συμπίπτουν.")
        make_guide(ctx.geom.spatialReference, ring[ia], ring[i1])


def get_spec(ctx):
    """Checks the polygon CRS and reads the wanted area / change from the box."""
    sr = ctx.geom.spatialReference
    try:
        geographic = (sr.type == "Geographic")
    except Exception:
        geographic = False
    if geographic:
        raise UserError(u"Το πολύγωνο είναι σε γεωγραφικές συντεταγμένες (μοίρες). Για "
                        u"υπολογισμό εμβαδού χρειάζεται προβολικό σύστημα, π.χ. ΕΓΣΑ87.")
    spec = parse_area(_state["target"])
    if spec is None:
        raise UserError(u"Γράψε πρώτα το εμβαδό που θέλεις στο πλαίσιο της γραμμής εργαλείων "
                        u"(π.χ. 1234,5 ή +2 για αύξηση κατά 2). Τωρινό εμβαδό: %.3f" % ctx.geom.area)
    return spec


class ToolArea(_PickTool):
    """Click vertex 1, then vertex 2. Vertex 2 slides along A-1 until the area equals the typed value."""

    def apply(self, ctx, pi, ri, i1, i2, click):
        spec = get_spec(ctx)
        ring = ctx.parts[pi][ri]
        ring[i2] = compute_area(ctx.parts, pi, ri, i1, i2, spec, ctx.geom.spatialReference,
                                ctx.geom.area)
        ctx.write()


class ToolAreaAlong(_PickTool):
    """Click vertex 1, then vertex 2. Vertex 2 slides along the line 1-2 it already lies on,
    staying exactly on it, until the polygon area equals the typed value."""

    def apply(self, ctx, pi, ri, i1, i2, click):
        ring = ctx.parts[pi][ri]
        neighbours(ring, i1, i2)          # checks that 1 and 2 are consecutive vertices
        spec = get_spec(ctx)
        ring[i2] = compute_area_on_side(ctx.parts, pi, ri, i2, i1, spec,
                                        ctx.geom.spatialReference, ctx.geom.area)
        ctx.write()


class _AxisAreaTool(_PickTool):
    """One click on a vertex. It slides along a fixed map direction until the area matches."""
    axis = (0.0, 1.0)

    def _click(self, x, y, button):
        if button != 1:
            self._picks = []
            return
        ctx = Ctx()
        pi, ri, iv = nearest_vertex(ctx.parts, x, y)
        spec = get_spec(ctx)
        ring = ctx.parts[pi][ri]
        ring[iv] = compute_area_axis(ctx.parts, pi, ri, iv, self.axis, spec,
                                     ctx.geom.spatialReference, ctx.geom.area)
        ctx.write()


class ToolAreaVertical(_AxisAreaTool):
    """Vertex moves north-south (map Y)."""
    axis = (0.0, 1.0)


class ToolAreaHorizontal(_AxisAreaTool):
    """Vertex moves east-west (map X)."""
    axis = (1.0, 0.0)


# ----------------------------------------------------------- buttons / combo
class ButtonClearGuide(object):
    def __init__(self):
        self.enabled = True
        self.checked = False

    def onClick(self):
        try:
            path = _guide_path()
            df, layers = _guide_layers()
            if not layers or not arcpy.Exists(path):
                raise UserError(u"Δεν υπάρχει γραμμή-οδηγός.")
            _empty_guide(path)
            arcpy.RefreshActiveView()
        except UserError as e:
            pythonaddins.MessageBox(e.args[0], TITLE)
        except Exception:
            _log("clear error: " + traceback.format_exc())
            pythonaddins.MessageBox(traceback.format_exc(), TITLE + " error")


def fmt_area(a):
    return ("%.2f" % a).replace(".", ",")


def set_box(text):
    """Writes text into the target-area box (and remembers it as the target).
    ArcMap 10.1 shows the new text when the box gets focus (a click inside it)."""
    _state["target"] = text
    combo = _state["combo"]
    if combo is not None:
        combo.value = text


class ButtonShowArea(object):
    """Writes the current area of the selected polygon into the target-area box."""

    def __init__(self):
        self.enabled = True
        self.checked = False

    def onClick(self):
        try:
            ctx = Ctx()
            set_box(fmt_area(ctx.geom.area))
        except UserError as e:
            pythonaddins.MessageBox(e.args[0], TITLE)
        except Exception:
            _log("area error: " + traceback.format_exc())
            pythonaddins.MessageBox(traceback.format_exc(), TITLE + " error")


class AreaBox(object):
    """Editable box for the wanted area (e.g. 1234,5) or a change (+2, -0,5)."""

    PRESETS = ["-5", "-1", "-0.5", "+0.5", "+1", "+5"]

    def __init__(self):
        _log("combo created")
        _state["combo"] = self
        self.items = list(self.PRESETS)
        self.editable = True
        self.enabled = True
        self.dropdownWidth = "WWWWWWWWWW"
        self.width = "WWWWWWWWWW"
        self.hintText = "area"
        self._text = u""

    def onSelChange(self, selection):
        _state["target"] = selection

    def onEditChange(self, text):
        self._text = text
        _state["target"] = text

    def onEnter(self):
        val = getattr(self, "value", None)
        _state["target"] = val if val else self._text

    def onFocus(self, focused):
        pass          # no work here: the area is only read when the button is pressed

    def refresh(self):
        pass
