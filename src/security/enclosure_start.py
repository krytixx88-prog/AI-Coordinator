"""Start-up files given to Python and Node inside an enclosure.

They open nothing: they only mend what the walls break without any security reason. A test that skips them
stays confined all the same.
"""

# A folder made for its owner alone (0o700) shuts the confined process out; pipes must be named under LOCAL.
PYTHON_START = r'''import os, sys
def _mend():
    import _winapi
    make = os.mkdir
    def mkdir(path, mode=0o777, *, dir_fd=None):
        return make(path, 0o777 if mode == 0o700 else mode)
    os.mkdir = mkdir
    def wrap(real):
        def call(name, *rest):
            if isinstance(name, str) and name[2:9].lower() in (".\\pipe\\", "?\\pipe\\") and name[9:15].upper() != "LOCAL\\":
                name = name[:9] + "LOCAL\\" + name[9:]
            return real(name, *rest)
        return call
    for word in ("CreateNamedPipe", "CreateFile", "WaitNamedPipe"):
        setattr(_winapi, word, wrap(getattr(_winapi, word)))
    import builtins, io, tempfile, uuid
    bs = chr(92)
    def _is_nul(path):
        if isinstance(path, bytes):
            path = path.decode("utf-8", "ignore")
        if not isinstance(path, str):
            return False
        norm = path.rstrip("/" + bs).lower()
        return norm in ("nul", bs + bs + "." + bs + "nul", bs + bs + "?" + bs + "nul") or norm.endswith(bs + "nul")
    def _nul_sink():
        base = os.environ.get("TEMP") or tempfile.gettempdir()
        os.makedirs(base, exist_ok=True)
        sink = os.path.join(base, f"aic-nul-{os.getpid()}-{uuid.uuid4().hex[:8]}.tmp")
        with _orig_open(sink, "ab"):
            pass
        return sink
    _orig_open = builtins.open
    def _safe_open(file, *args, **kwargs):
        if _is_nul(file):
            try:
                return _orig_open(file, *args, **kwargs)
            except PermissionError:
                return _orig_open(_nul_sink(), *args, **kwargs)
        return _orig_open(file, *args, **kwargs)
    builtins.open = _safe_open
    io.open = _safe_open
    _orig_os_open = os.open
    def _safe_os_open(path, flags, *args, **kwargs):
        if _is_nul(path):
            try:
                return _orig_os_open(path, flags, *args, **kwargs)
            except PermissionError:
                return _orig_os_open(_nul_sink(), flags | os.O_CREAT, *args, **kwargs)
        return _orig_os_open(path, flags, *args, **kwargs)
    os.open = _safe_os_open
if sys.platform == "win32":
    _mend()
'''

# Node waits for ever on the named pipes it opens for its children: files take their place.
NODE_START = r'''"use strict";
const cp = require("child_process"), fs = require("fs"), os = require("os"), path = require("path");
const { Readable, Writable } = require("stream"), { promisify } = require("util");
const real = { spawn: cp.spawn, spawnSync: cp.spawnSync, realpath: fs.realpathSync };
// Node 22 runs each test file in a child whose named pipes never open here, and refuses the option that prevents it
// in NODE_OPTIONS: the same command starts again once, with that option, on the same streams and behind the same walls.
const [major, minor] = process.versions.node.split(".").map(Number), asked = process.execArgv;
if (asked.includes("--test") && !asked.some((x) => x.startsWith("--watch")) && (major > 22 || (major === 22 && minor >= 8))
    && ![...asked, process.env.NODE_OPTIONS || ""].some((x) => x.includes("test-isolation"))) {
  const r = real.spawnSync(process.execPath, ["--experimental-test-isolation=none", ...asked, ...process.argv.slice(1)], { stdio: "inherit" });
  if (r.error) throw r.error;
  process.exit(r.status === null ? 1 : r.status);
}
let n = 0;
const file = () => path.join(os.tmpdir(), "canal-" + process.pid + "-" + n++);
// Windows libuv opens the native NUL device for ignored standard descriptors.
// Use only fresh files in the enclosure's existing private temporary folder.
const discard = (i, entries) => {
  const name = file();
  let fd = fs.openSync(name, "wx+");
  try {
    if (i === 0) {
      fs.closeSync(fd); fd = undefined;
      fd = fs.openSync(name, "r"); // empty input: immediate EOF
    }
    entries.push({name, fd});
    return fd;
  } catch (e) {
    if (fd !== undefined) fs.closeSync(fd);
    fs.rmSync(name, {force: true});
    throw e;
  }
};
const closeDiscarded = entries => {
  for (const e of entries) if (e.fd !== undefined) {
    fs.closeSync(e.fd); e.fd = undefined;
  }
};
const removeDiscarded = entries => {
  // A Windows descendant may briefly hold a file; the enclosure also cleans its temp folder.
  for (const e of entries) try { fs.rmSync(e.name, {force: true}); } catch (_) {}
};
const rp = (p, o) => {
  try { return real.realpath(p, o); }
  catch (e) { if (e.code !== "EPERM" && e.code !== "EACCES") throw e; fs.accessSync(p); return path.resolve(String(p)); }
};
rp.native = rp; fs.realpathSync = rp;
fs.realpath = (p, o, f) => { f = f || o; let r, x = null; try { r = rp(p); } catch (e) { x = e; } process.nextTick(f, x, r); };
fs.realpath.native = fs.realpath; fs.promises.realpath = async (p) => rp(p);
const split = (a, o) => Array.isArray(a) ? [a, o || {}] : [[], a || o || {}];
const wanted = (s) => {
  s = Array.isArray(s) ? s.slice() : [s, s, s];
  while (s.length < 3) s.push("pipe");
  return s.map((x) => x === undefined || x === null || x === "overlapped" ? "pipe" : x);
};
cp.spawnSync = function (cmd, a, o) {
  let args; [args, o] = split(a, o);
  const names = [], out = [null, null, null], ignored = [], opened = [];
  let r;
  try {
    const stdio = wanted(o.stdio).map((x, i) => {
      if (x === "ignore" && i <= 2) return discard(i, ignored);
      if (x !== "pipe") return x;
      const name = file();
      if (i === 0) {
        fs.writeFileSync(name, o.input === undefined || o.input === null ? "" : o.input, {flag: "wx"});
        names[i] = name;
      }
      const fd = fs.openSync(name, i === 0 ? "r" : "wx+");
      names[i] = name;
      opened[i] = fd; return fd;
    });
    r = real.spawnSync(cmd, args, { ...o, input: undefined, stdio });
    opened.forEach(fd => fs.closeSync(fd));
    opened.length = 0;
    names.forEach((f, i) => {
      if (i) { const b = fs.readFileSync(f); out[i] = o.encoding && o.encoding !== "buffer" ? b.toString(o.encoding) : b; }
    });
    return { ...r, output: out, stdout: out[1], stderr: out[2] };
  } finally {
    opened.forEach(fd => fs.closeSync(fd));
    closeDiscarded(ignored);
    removeDiscarded(ignored);
    names.forEach(f => { try { fs.rmSync(f, { force: true }); } catch (_) {} });
  }
};
const must = (r, cmd) => {
  if (r.error) throw Object.assign(r.error, r, { error: undefined });
  if (r.status !== 0) throw Object.assign(new Error("Command failed: " + cmd + "\n" + (r.stderr || "")), r);
  return r.stdout;
};
cp.execFileSync = (cmd, a, o) => { let args; [args, o] = split(a, o); return must(cp.spawnSync(cmd, args, o), cmd); };
cp.execSync = (cmd, o) => must(cp.spawnSync(cmd, [], { ...o, shell: (o && o.shell) || true }), cmd);
cp.spawn = function (cmd, a, o) {
  let args; [args, o] = split(a, o);
  const kinds = wanted(o.stdio);
  if (kinds.includes("ipc")) throw new Error("Enceinte : canal entre processus Node (fork) non disponible.");
  const names = [], streams = [], ignored = [], opened = [], heard = [];
  let child;
  try {
    const stdio = kinds.map((x, i) => {
      if (i <= 2 && (x === "ignore" || (i === 0 && x === "pipe"))) return discard(i, ignored);
      if (x !== "pipe") return x;
      const name = file();
      const fd = fs.openSync(name, "wx+");
      names[i] = name;
      opened[i] = fd; return fd;
    });
    // Read through handles of our own: a shared one would move the place where the child writes.
    names.forEach((f, i) => { heard[i] = fs.openSync(f, "r"); });
    child = real.spawn(cmd, args, { ...o, stdio });
  } catch (e) {
    heard.forEach(fd => fs.closeSync(fd));
    throw e;
  } finally {
    opened.forEach(fd => fs.closeSync(fd));
    closeDiscarded(ignored);
    if (!child) {
      removeDiscarded(ignored);
      names.forEach(f => { try { fs.rmSync(f, {force: true}); } catch (_) {} });
    }
  }
  let over = false;
  names.forEach((f, i) => {
    let at = 0, live = true;
    const st = new Readable({
      read() {
        const look = () => {
          if (!live) return;
          const b = Buffer.alloc(65536), k = fs.readSync(heard[i], b, 0, 65536, at);
          if (k) { at += k; st.push(b.subarray(0, k)); }
          else if (over) { live = false; fs.closeSync(heard[i]); fs.rmSync(f, { force: true }); st.push(null); }
          else setTimeout(look, 15);
        };
        look();
      }
    });
    child[i === 1 ? "stdout" : "stderr"] = st; child.stdio[i] = st; streams.push(st);
  });
  if (kinds[0] === "pipe") child.stdin = new Writable({
    write(b, e, f) { f(new Error("Enceinte : entrée d'un processus Node enfant non disponible.")); }
  });
  const emit = child.emit;
  child.emit = function (ev, ...r) {
    if (ev === "exit" || ev === "error") over = true;
    if (ev !== "close") return emit.call(child, ev, ...r);
    removeDiscarded(ignored);
    const waited = streams.filter((x) => !x.readableEnded && x.readableFlowing !== null);
    let left = waited.length;
    if (!left) return emit.call(child, ev, ...r);
    waited.forEach((x) => x.once("end", () => { if (!--left) emit.call(child, ev, ...r); }));
    return true;
  };
  return child;
};
cp.execFile = function (cmd, ...rest) {
  const f = typeof rest[rest.length - 1] === "function" ? rest.pop() : undefined;
  const [args, o] = split(...rest), c = cp.spawn(cmd, args, o), t = ["", ""];
  let done = false;
  c.stdout.on("data", (d) => { t[0] += d; }); c.stderr.on("data", (d) => { t[1] += d; });
  const say = (e) => { if (!done) { done = true; if (f) f(e, t[0], t[1]); } };
  c.on("error", say);
  c.on("close", (code, signal) => say(code === 0 ? null
    : Object.assign(new Error("Command failed: " + cmd + "\n" + t[1]), { code, signal, stdout: t[0], stderr: t[1] })));
  return c;
};
cp.exec = (cmd, o, f) => typeof o === "function" ? cp.execFile(cmd, [], { shell: true }, o)
  : cp.execFile(cmd, [], { ...o, shell: (o && o.shell) || true }, f);
for (const g of [cp.exec, cp.execFile]) g[promisify.custom] = (...a) => new Promise((yes, no) =>
  g(...a, (e, stdout, stderr) => e ? no(e) : yes({ stdout, stderr })));
require("module").syncBuiltinESMExports();
'''
