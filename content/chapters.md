# A | execution | From a shell command to native execution

## launch | What executes `python script.py`?
A shell first parses words, quoting, redirections and expansions. Command lookup may find a function, builtin, alias expansion or executable through PATH. `type -a python` is more informative than assuming the first PATH entry wins. For an external foreground command, an interactive shell commonly creates a child and waits while the child executes a new program image. Shell optimizations and job control affect details: do not assert that every command always calls fork and then execve.

`execve` is a Linux system call: its inputs are an executable pathname, an argument vector and an environment vector. Success replaces the calling process image and does not return to the old instruction stream. It preserves the process ID. File descriptors survive except those marked close-on-exec. The kernel does not interpret Python syntax here; it recognizes an executable format or script interpreter directive. An exec error returns to the caller with an errno, such as ENOENT or EACCES.

For a dynamically linked ELF executable, the kernel maps loadable program segments and arranges execution through the interpreter named by PT_INTERP. The dynamic linker maps required shared libraries, performs relocations and ultimately transfers control to the executable's startup code. C runtime startup precedes CPython's main entry. Some builds link libpython; others embed more runtime code in the executable. Inspect the artifact instead of assuming one linking scheme.

```bash
type -a python
python -c 'import sys; print(sys.executable)'
readelf -h "$(python -c 'import sys; print(sys.executable)')"
readelf -l "$(python -c 'import sys; print(sys.executable)')"
strace -f -e trace=process,openat,mmap python -c 'print(7)'
```

Inspect execve arguments, PT_INTERP and LOAD entries, and mmap calls. These commands inspect the selected local build, not all CPython distributions. The packaged experiment records stdout, stderr, exit status and tool availability. Source: `Modules/main.c` at v3.12.3; Linux execve(2); System V ELF program loading.

## memory | Address translation is not Python evaluation
The CPU executes native instructions from CPython, its C runtime, shared libraries and native extensions. A Python bytecode opcode is data decoded by that native interpreter. On a conventional Linux x86-64 build, instruction fetch uses virtual addresses translated through the MMU and page tables. A TLB caches translations. User-mode code cannot directly replace arbitrary kernel page-table entries.

A process address space is a set of virtual mappings with permissions and backing objects. ELF sections organize linking information such as symbols and debug data; program headers describe loadable segments the loader actually maps. Several sections can belong to one segment, and some sections are never loaded. Do not describe each section as an independent memory allocation.

The main thread has a native stack, and allocated objects live in allocator-managed memory. CPython allocations can come from arenas and pools, C allocation or memory mappings. `[heap]` in `/proc/PID/maps` does not contain every Python object. Shared libraries and anonymous mappings occupy other regions; ASLR changes positions across runs. The schematic memory explorer deliberately uses region labels rather than fake measured addresses.

Demand paging means a mapping need not immediately have every page resident. A page fault transfers control to the kernel, which may supply a zero page, load file-backed data, perform copy-on-write or reject an access. A minor fault need not perform disk I/O; a major fault generally requires I/O. A segmentation fault is not the normal outcome of every page fault. RSS, virtual size and Python object size measure different quantities.

```bash
python -c 'import os; print(open("/proc/self/maps").read())'
python -c 'import resource; print(resource.getrusage(resource.RUSAGE_SELF))'
```

The maps probe observes virtual regions, not page-table contents or exact object ownership. `id(x)` in CPython is tied to object identity/address, but not a portable physical address. Source: proc_pid_maps(5), mmap(2), ELF specification.

## compile | Source, AST, code objects and frames
CPython is an implementation of the Python language, not a synonym for the language specification. PyPy, GraalPy and other implementations may use different representations and execution engines. This lab's implementation details are pinned to CPython 3.12.3. Runtime measurements use the version printed in evidence; your Linux Mint baseline is 3.12.3.

The CPython entry flow initializes configuration, runtime/interpreter state and the initial thread state before running the requested command, module or file. `Modules/main.c` leads into interpreter initialization in `Python/pylifecycle.c`. Startup also establishes import machinery and normally imports site. Flags and environment settings affect initialization. Do not infer the entire startup path from the first Python statement in your file.

For source execution, tokenization supplies tokens to the parser, which constructs an AST. Compilation validates and translates AST structure into code objects containing instructions and associated constants, names, source-location and exception information. The top-level code object is executed in a module namespace. A function definition creates a function object referring to a code object and globals; the function body runs only when called.

A code object describes executable Python code; it is not a running call. A frame holds execution state such as locals, operand-stack slots and instruction position. In 3.12, an internal `_PyInterpreterFrame` and a materialized Python frame object are distinct; a `PyFrameObject` need not be allocated eagerly for every call. Interpreter state contains interpreter-wide resources; thread state contains execution state for a thread attached to that interpreter. These are C runtime structures, not Python dictionaries you can freely edit.

```python
import ast, dis, types
source = 'def twice(x):\n    return x * 2\n'
tree = ast.parse(source)
code = compile(tree, '<probe>', 'exec')
print(ast.dump(tree, indent=2))
print([type(c).__name__ for c in code.co_consts])
namespace = {}
exec(code, namespace)
dis.dis(namespace['twice'], adaptive=True, show_caches=True)
```

The browser's fixed bytecode trace is a simplified stack model, not a native interpreter. Use the packaged `dis` experiment for measured opcodes on your exact runtime. Source: compile.c, ceval.c, bytecodes.c and pycore_frame.h in the source explorer.

## evaluation | Bytecode dispatch and native calls
The CPU never jumps directly to a Python source line. `_PyEval_EvalFrameDefault` executes the frame's instruction stream in native code, with specialized instructions and inline caches used by CPython 3.12. `Python/bytecodes.c` is a source of instruction definitions used in generating interpreter cases. Bytecode details are implementation/version dependent, so a 3.11 disassembly must not be silently labeled 3.12.3.

A simplified `x + 1` trace loads references, invokes binary-operation semantics and returns a reference. Actual `BINARY_OP` can involve specialization, type slots, reference-count changes and error handling. It is not always one hardware add instruction. Python integers are objects; arbitrary precision and subclass behavior matter. A bytecode count is not a reliable cycle count or benchmark.

Python calls create interpreter execution frames. Since 3.11, many Python-to-Python calls are handled without recursively invoking a new C evaluator call per Python frame. Native C stack depth and Python frame depth therefore do not have a one-to-one relationship. A C builtin or extension runs native instructions through Python's calling conventions; some may release the GIL around blocking or computational work, but that depends on implementation.

An extension module is usually a platform-specific shared object exposing an initialization function. Import machinery loads it using an extension loader; the OS dynamic linker resolves its native dependencies. Matching a filename is insufficient: Python ABI, architecture and dependent shared libraries must be compatible. A pure-Python wheel and a native wheel have different compatibility constraints.

Observe `dis`, code constants, traceback frames and inspect.currentframe for a controlled function. For native transitions, use the provided GDB recipe on a debug-symbol-enabled matching interpreter. This workspace has no GDB measurement; source inspection alone does not prove a particular dynamic call path.

## objects | References, refcounts, cycles and allocators
A CPython object begins with implementation bookkeeping represented by PyObject-related C definitions. The header supplies reference-count/type information; variable-sized types add size information. Object headers and layout differ under build options and versions. A Python variable name is a binding to an object, not an inline copy of that object's entire payload.

Assigning `b = a` adds another binding to the same list. Mutating through b is visible through a. Rebinding b changes one namespace entry. Reference counts track owned references, including temporary internal references. `sys.getrefcount(x)` itself creates a temporary reference, and internal optimizations mean absolute counts are poor teaching invariants. In 3.12 some objects are immortal: do not promise that every reference operation changes their reported count.

Reference counting can promptly reclaim unreachable non-cyclic objects when their count reaches zero. A cycle can retain positive counts after external references disappear. CPython's cyclic GC supplements reference counting by tracking participating containers and identifying unreachable cycles. Disabling cyclic GC does not disable reference counting. `__del__`, weak references, resurrection and interpreter shutdown add complications; file/resource lifetimes should use explicit context management.

Pymalloc handles small allocations in size classes using pools and arenas; in the inspected 3.12 implementation the small-request threshold is 512 bytes. Larger requests normally go to underlying allocation paths. Freeing one Python object does not imply returning a physical page to the OS: another object can keep a pool/arena live and the C allocator can retain memory. `sys.getsizeof` is shallow, while tracemalloc traces selected Python allocations and does not equal total RSS.

```python
import gc, sys, tracemalloc
tracemalloc.start()
a = []; b = a; a.append(a)
print(a is b, gc.is_tracked(a), sys.getsizeof(a))
del a, b
print('unreachable collected:', gc.collect())
print(tracemalloc.get_traced_memory())
```

Exact collected counts vary with unrelated interpreter state. The experiment establishes aliasing and collectability, not a full physical memory trace. Source: Include/object.h, Objects/obmalloc.c, Modules/gcmodule.c at v3.12.3.

## nativeinstructions | Read an actual native call boundary
A compiled C function helps separate machine execution from Python bytecode. The native specimen declares a static integer, a local integer and a malloc allocation, then prints their virtual addresses. The local's address refers to a stack allocation in the unoptimized example; the allocated block is owned through a pointer. Optimized native code can eliminate stack slots or keep values in registers, so that correspondence is not a language guarantee.

On x86-64 System V, registers such as RIP, RSP and the argument registers participate in execution according to the ABI. A call instruction transfers control and records a return address; ret transfers back using saved state. A disassembler renders machine instruction bytes into assembly notation. Its output depends on target architecture, compiler flags and linking. CPython LOAD_FAST is not one of those hardware instructions.

```bash
python experiments/native_probe.py
```

Inspect evidence/native.json for actual compiler output, PT_LOAD program headers, section listings and main disassembly. Read the loads/address calculations before the printf call. Position-independent code and relocation influence how globals and external functions are addressed. A PLT entry can participate in external function linkage depending on linking configuration.

The experiment does not single-step CPython, measure page tables or prove where all Python objects reside. It supplies a small native observation to reuse when understanding the interpreter executable. GDB commands for a matching debug build are in experiments/README.md; those commands were not run in this workspace.


## startupconfig | Startup configuration has an owner and an order
There is no single universal list of directories hardcoded in a script. The process receives argv and an environment from its launcher. CPython interprets command-line switches, environment variables and installation information through its configuration machinery. An embedding application can also initialize Python through C configuration APIs, changing assumptions that hold for the ordinary command-line interpreter.

Distinguish initialization of the process image from initialization of a Python interpreter. execve and the dynamic linker establish native mappings and startup state. CPython then establishes runtime structures and an interpreter with modules, builtins and execution machinery. A process can contain more than one Python interpreter; that does not mean every Python object or extension is safely shared between them. Thread state identifies a thread's execution context attached to an interpreter.

For normal CLI startup, site processing happens before your script begins. This is why executable .pth lines can run before your first statement and why disabling site affects installed packages. `-E` ignores Python environment variables, `-S` suppresses automatic site import, `-s` disables the user site, and `-I` requests isolated mode with additional path/environment restrictions. These switches are not synonyms. Inspect the selected version's help and sys.flags when comparing modes.

```bash
python -c 'import sys; print(sys.flags); print(sys.prefix, sys.base_prefix); print(sys.path)'
python -E -c 'import sys; print(sys.flags); print(sys.path)'
python -S -c 'import sys; print(sys.flags); print(sys.prefix, sys.base_prefix); print(sys.path)'
python -I -c 'import sys; print(sys.flags); print(sys.path)'
```

Prediction: which result changes if a dependency is installed only in site-packages? Which result changes if PYTHONPATH points at a disposable module? Change one input at a time. Environment contamination and path initialization are different from whether pip can find a requirement on an index.

Observe the runtime snapshot and the pinned getpath.py/site.py source. In 3.12 the prefix behavior with -S inside a venv is tied to site processing; the documented 3.14 change moves that adjustment earlier. A live latest-doc example can therefore be wrong for your exact baseline even though both examples are valid for their own versions.

## objectcalls | Trace `increment(7)` across representation boundaries
For the fixed function `def increment(x): return x + 1`, compilation creates a code object with a local name x and a constant 1. The function object connects that code with its global namespace and call-related information. Calling it passes object references; it does not paste the caller's source into the callee.

At a Python execution level, a frame's local slot refers to the argument object. LOAD_FAST obtains that reference, LOAD_CONST obtains the constant reference, and binary-operation machinery computes a result object according to the operands' types. The return operation hands a result reference to the caller. The browser's stack model shows those abstract transitions but omits specialized instructions, borrowed/owned reference details and failure paths.

At the C implementation level, the function vectorcall path and evaluator cooperate to create/use interpreter-frame state. `Objects/call.c` and `Python/ceval.c` provide relevant entry points; exact call routing depends on whether the caller is C code, Python bytecode or another specialized path. Follow the actual call sites, rather than treating one function name as a universal call stack.

For built-in int addition, `Objects/longobject.c` contains native implementation paths. Compact integers can use a short optimized path; larger integers require digit-wise arbitrary-precision operations and a result allocation strategy. User-defined objects can implement addition differently or raise. The expression's meaning cannot be reduced to one CPU ADD instruction for every input.

```python
import dis

def increment(x):
    return x + 1

print(increment(7))
print(increment(10**100))
try:
    increment('7')
except TypeError as e:
    print(type(e).__name__, str(e))
dis.dis(increment, show_caches=True, adaptive=True)
```

Predict which layer decides the string case is invalid. A failed BINARY_OP leaves an exception for the interpreter's error path rather than a normal returned value. The exact message and disassembly should be recorded on your version. Use source files to explain the transition and measured output to establish what happened for this invocation.

# B | imports | Import is a stateful protocol

## identities | Module, package and distribution are different entities
A module is a runtime object with a namespace, normally stored in `sys.modules` under its fully qualified name. Source files, extension modules and builtins can all supply modules. A package is a module with a `__path__` used to search for children. A distribution is an installed/releasable project described by metadata; one distribution can supply several import packages, and a namespace package can be supplied by multiple distributions.

The specimen distribution is `trace-probe-lab`, the import package is `trace_probe`, and the console command is `trace-probe`. These strings belong to different namespaces. Name normalization for distribution lookup does not imply replacing every hyphen by an underscore in an import. Ask `importlib.metadata.packages_distributions()` for installed evidence, not a universal one-to-one rule.

A regular package has `__init__.py`, which executes when the package is first imported in that interpreter. An implicit namespace package can lack that file and aggregate search portions. Absence of `__init__.py` is therefore not proof that import must fail. Conversely, putting it anywhere does not install a package or make its parent directory searchable.

```python
import importlib.util, importlib.metadata as md
spec = importlib.util.find_spec('trace_probe')
print(spec)
print(md.version('trace-probe-lab'))
```

A distribution can have metadata installed while its expected import package is absent because discovery or packaging was wrong. The two probes answer different questions. For dotted names, find_spec may import the parent; inspection is not always side-effect free.

## path | Why working directory changes imports
For ordinary `python script.py`, the script directory is normally the first search entry. For `python -m package.module`, the current working directory is normally first. In interactive and `-c` modes an empty string can denote the current directory. Safe-path and isolated modes change this. PYTHONPATH, standard-library locations, extension locations and site processing add other entries; runtime code can also mutate sys.path.

CPython's path initialization uses executable location, configuration, installation landmarks and environment variables. `site.py` then normally adds site-packages and processes configuration. In 3.12 virtual-environment prefix adjustment involves site. Since 3.14 it happens during path initialization, so `-S` has different prefix effects. The v3.12.3 getpath.py and site.py records keep this distinction explicit.

A src layout puts importable code below `src/`, leaving the repository root insufficient to import it by accident. Installation supplies a supported path or mechanism. A flat layout can let tests import the checkout while a built wheel omits files, hiding distribution errors. A regular wheel install into a clean environment and execution outside the checkout tests a different boundary from a passing editable import.

`.pth` files are processed by site in designated site directories. Path lines add existing directories. Lines starting with `import` followed by a space or tab can execute at startup. Arbitrary `.pth` files dropped anywhere on sys.path are not automatically processed. `.pth` is an input to Python startup machinery, not a TOML field.

```bash
python -c 'import sys; print(sys.executable); print(*sys.path, sep="\n")'
python -S -c 'import sys; print(sys.prefix, sys.base_prefix); print(sys.path)'
python -I -c 'import sys; print(sys.path)'
```

Compare controlled modes on your interpreter, and do not generalize the output to all versions or embedded interpreters. The import simulator builds sys.path from the launch mode, flags and .pth files, using rules measured on Ubuntu python3.12; it does not run sitecustomize or the code in .pth import lines.

## machinery | Cache, finders, specs and loaders
`sys.modules` is a mapping of names to module objects already participating in import. A cache hit normally returns the existing module without rerunning top-level code. Assigning None as a cache value can deliberately block an import. Deleting a key does not delete all references to the old module and can permit another module object for the same name later.

On a miss, import consults meta-path finders in sys.meta_path. A finder returns a ModuleSpec describing how the module can be created and executed. The path-based finder delegates along path entries, with sys.path_hooks creating path-entry finders and sys.path_importer_cache caching them. FileFinder examines supported suffixes in a directory and associates candidates with loaders. Not every module is a .py file and not every finder uses the filesystem.

A loader creates or supplies a module and executes it. Import places the module in sys.modules before executing its body to support recursive import. If execution fails, the failing module's new cache entry is removed, but successfully imported dependencies and external side effects may remain. Import is not a transaction over the whole process.

SourceFileLoader reads source or acceptable cached bytecode, obtains a code object and executes it in the module namespace. ExtensionFileLoader loads native modules. Builtin and frozen importers provide other paths. Source hash/timestamp validation controls cache reuse, but a .pyc is not the loaded module object's mutable namespace.

Use the source explorer's `_find_and_load_unlocked` and FileFinder excerpts, then the full pinned files to follow delegation. This lab's simulator omits import locks, custom loader code, frozen/builtin precedence and path-entry cache invalidation. It shows an intentionally bounded path-based model.

## partial | Circular imports and module execution
Suppose alpha inserts its module object then begins `from beta import value`. Beta starts and asks `from alpha import ready` before alpha binds ready. Alpha exists in sys.modules but its namespace is incomplete. The failure is about execution order and missing bindings, not merely the graph containing a cycle. A cycle can succeed if no unavailable names are needed during initialization.

Prefer moving shared definitions to a lower-level module or delaying an import when that matches ownership. Blindly adding a local import can hide an undesirable dependency or move a failure to runtime. Explain the dependency boundary before choosing a fix.

`python -m pkg.tool` resolves a module through import machinery and executes it with `__name__ == '__main__'` while retaining package context. Direct execution of `pkg/tool.py` normally lacks that package context, so a relative import like `from .core import f` can fail. `__package__` and `__spec__` inform relative-name resolution; `__file__` describes origin when present but is not guaranteed for every module.

```python
# Put in a disposable package, then compare direct and -m execution.
import sys
print(__name__, __package__, __spec__, globals().get('__file__'))
print('cached self:', sys.modules.get(__name__))
```

Import shadowing occurs when an earlier candidate wins, such as a local json.py masking the standard library's path-based json package. Renaming the file and restarting may be necessary because the process cache remains. `importlib.invalidate_caches()` refreshes finder caches; it does not clear sys.modules or magically reset side effects.

## bytecache | What a .pyc does and does not cache
A .pyc contains a header and marshalled code representation, not the previous live objects from the module. CPython normally writes bytecode below __pycache__ with an interpreter/optimization tag. Timestamp-based caches compare source metadata; hash-based modes use a source hash according to their validation policy. A valid cache can avoid parsing/compilation, but executing module top-level code still occurs on a new import in a new process.

`-B` or PYTHONDONTWRITEBYTECODE suppresses writing caches; it does not mean imports bypass sys.modules. A cache directory is not a packaging lockfile. A read-only source tree can still be importable even when caches cannot be written. Native extensions do not become .pyc files.

Measure compilation separately from import execution using a module that prints once, a fresh process, and `-X importtime`. Treat importtime as instrumented measurements with warm filesystem caches and process-startup effects, not universal latency. The included experiment prints module identity and origin to expose what is actually cached.


## hooks | Observe a finder without replacing the import system
A meta-path finder is an object participating in a Python protocol, not a directory on disk. Its find_spec method receives a module name and parent path context and can return a ModuleSpec or decline with None. A finder that always declines can observe attempted resolution without supplying code, provided the program eventually removes it.

```python
import importlib.abc
import sys

class Observe(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        print('query', fullname, 'parent path', path)
        return None

observer = Observe()
sys.meta_path.insert(0, observer)
try:
    import fractions
    import fractions
finally:
    sys.meta_path.remove(observer)
```

This is a local recipe, not an automatic browser execution. Some imports may already be cached by your startup or the imports in this probe. The second fractions import normally does not query the finder again because sys.modules supplies the cached module. Running in a fresh process reduces unrelated state; it does not make every dependency query deterministic across Python distributions.

PathFinder is itself one of the meta-path participants. It uses path entry finders generated through sys.path_hooks and cached in sys.path_importer_cache. A None cache value there means no suitable path-entry finder was found; it is not the same contract as None in sys.modules, which blocks importing that module name. Similar-looking dictionaries can have different semantics because different code consumes them.

FileFinder commonly recognizes source, bytecode and native-extension suffixes through associated loader factories. Directory-content caches and filesystem timestamp granularity can influence finding newly created files. invalidate_caches addresses finder caches; deleting a sys.modules entry addresses a different layer. Neither resets an imported module's external side effects.

## namespaceprecedence | A namespace portion is a provisional candidate
Consider search roots /a and /b. Both contain a directory acme without __init__.py; /a supplies one.py and /b supplies two.py. A path-based search can accumulate both acme portions and create an implicit namespace package with a multi-entry path. Importing acme.two then searches those portions for the child.

Now add /b/acme/__init__.py. A regular package found during the search wins over accumulated namespace portions. The resulting package path normally points at the regular package location, so /a/acme/one.py is not automatically its child. Deleting __init__.py and repeating in the same process can still return the old regular package from sys.modules. The filesystem and runtime module cache have independent lifetimes.

Use the namespace preset in Imports. Trace acme.two, add __init__.py in /b, reset the virtual cache and trace acme.one. Then repeat without resetting the cache to identify why the result can differ. The simulator's tests explicitly cover a later regular package overriding an earlier namespace portion.

This model omits custom package __path__ mutation and meta-path finders that can override filesystem behavior. In a real program, inspect module.__spec__, module.__path__ and sys.modules as well as directory contents. A tree listing alone cannot tell you what an already-running interpreter will import.

# C | environments | Virtual environments are filesystem and startup conventions

## anatomy | What venv creates and how it is recognized
`python -m venv .venv` runs standard-library Python code that creates directories, configuration, interpreter links/copies and activation scripts. Unless disabled it invokes ensurepip to bootstrap pip from bundled wheels. CPython 3.12 no longer includes setuptools as a core venv dependency. The shell prompt is not evidence that the selected interpreter is correct.

On POSIX, expect pyvenv.cfg, bin/ and lib/pythonX.Y/site-packages. The configuration's home identifies the base Python installation. include-system-site-packages controls exposure of base site-packages during site processing. A symlink to the base interpreter does not imply every interpreter path and prefix points to the base environment; startup consults the environment configuration.

Inside a recognized environment, sys.prefix differs from sys.base_prefix. sys.executable identifies the invoked interpreter location; filesystem realpath can resolve through a symlink. Activation usually prepends bin to PATH and sets VIRTUAL_ENV and prompt information. It modifies the current shell when sourced; executing the activation file in a child cannot modify its parent's environment.

```bash
python -m venv /tmp/inspect-env
/tmp/inspect-env/bin/python -c 'import sys; print(sys.executable, sys.prefix, sys.base_prefix)'
cat /tmp/inspect-env/pyvenv.cfg
```

Use a fresh disposable directory rather than overwrite an existing one. The absolute interpreter path works without activation. VIRTUAL_ENV alone is not a reliable runtime test because activation is optional. Version-sensitive `-S` behavior is explained in the import chapter.

## relocation | Why a renamed environment can select the old path
Generated activation scripts contain the environment path. Console entry-point scripts normally have absolute interpreter paths in their shebangs. Renaming a parent directory does not rewrite those bytes. After relocation, sourcing the script can prepend a stale bin directory, while a script shebang can point to a nonexistent interpreter. The shell can then find a different python later on PATH, even though the prompt appears activated.

Inspect `type -a python`, sys.executable, sys.prefix, the activate file and the first line of the failing command. Do not repair only the prompt or one symlink and assume reproducibility. Recreate the environment at its final path from declared dependencies and verify imports from outside the checkout.

The experiments include a disposable relocation case and retain the old paths in captured output. Nothing modifies the user's actual course venv. Deactivation restores shell variables according to that script; it does not uninstall dependencies or stop running processes.

Venvs isolate Python installation locations, not kernel resources, networks, system libraries, arbitrary environment variables or all executable lookup. `subprocess.run(['gcc', ...])` can still find a system compiler. Containers use other OS mechanisms and still share the host kernel in typical Linux deployments. Choose the boundary required by the experiment.

## pipidentity | Why `python -m pip` matters
A command named pip is a script found through shell resolution. Its shebang can target a different interpreter from the command named python. `python -m pip` asks the selected interpreter to locate and execute the pip module, aligning the package operation with that interpreter. It still depends on that interpreter having pip installed and does not repair all environmental contamination.

```bash
python -m pip --version
python -c 'import sys, sysconfig; print(sys.executable); print(sysconfig.get_paths())'
python -m pip check
```

Pip's version output includes its installation path and interpreter version. `pip check` tests installed dependency compatibility according to metadata; it does not prove imports, correct wheel contents, program behavior or a fully reproducible environment. Package-manager success and application correctness are separate observations.


## shebang | A command wrapper selects an interpreter before Python imports
A POSIX console script is usually a small executable text file beginning with a shebang identifying an interpreter. When the OS launches that file, interpreter selection happens before its Python imports. The generated wrapper then imports the entry-point target and calls it. A source package can be valid while the command fails because its interpreter path is stale.

For the specimen, [project.scripts] advertises trace-probe = trace_probe.cli:main. The backend writes entry-point metadata. Pip creates the executable wrapper during installation. Inspect each separately: the TOML string, wheel entry_points.txt, installed wrapper and imported module origin are observations from different phases.

```bash
command -v trace-probe
head -n 5 "$(command -v trace-probe)"
python -c 'import importlib.metadata as m; print(m.distribution("trace-probe-lab").read_text("entry_points.txt"))'
python -c 'import trace_probe; print(trace_probe.__file__)'
```

Run these only after installing the specimen in a disposable environment. If the command cannot be found, command -v returns no path; inspect that result before running head. Avoid assuming an activated prompt establishes which script the shell will select.

The relocation experiment uses an environment without pip so it can expose activation-path behavior independently from console-wrapper generation. The lifecycle experiment covers generated console commands. Together they explain two literal-path failure mechanisms; they do not claim that every relocated interpreter itself refuses to run.

# D | entities | Packaging components and their interfaces

## vocabulary | Identify each component before tracing the pipeline
pip is an installer and build frontend implemented as Python software. It resolves requirements, obtains distributions, invokes backends when necessary and installs artifacts. setuptools is a build backend plus related tooling: it interprets project configuration and constructs distributions. `build` is a separate PyPA build frontend commonly invoked as `python -m build`. It builds artifacts; it is not the same command as pip installing them.

A wheel is a built-distribution archive format with a .whl filename, ZIP structure, package files and dist-info metadata. The historical `wheel` project also supplied tooling/library support. Do not confuse that project with the file format or assume every modern backend requires the wheel package to be separately listed. The inspected setuptools backend can build this specimen without an explicit wheel dependency; consult actual backend requirements.

`packaging` is a Python library providing primitives such as version/specifier parsing, requirements, markers and tags. It is not an installer. PyPI is an index/repository service; an index is a discovery interface that can be implemented by other servers or local sources. A distribution can be found without PyPI, such as a local wheel or a configured internal index.

An sdist is a source distribution intended to contain what is required to build the project. It usually requires a compatible build environment to turn it into a wheel. A wheel contains built installation artifacts and can often be installed without running a project build backend. Native wheels avoid local compilation only when compatible with the target system.

Distribution metadata describes name, version, supported Python and requirements. Entry-point metadata maps named commands or plugin groups to Python objects. The installer generates executable wrappers for console scripts; it does not copy a shell command from [project.scripts] and execute it during installation.

## history | Why setup.py is not the protocol
Historically distutils and setup.py combined imperative project configuration and commands. Setuptools extended that machinery. Running setup.py directly entangles the frontend with backend internals and assumes backend requirements are already importable. Distutils left the standard library in Python 3.12; compatibility code can still exist inside setuptools, so absence from stdlib does not prove no tool contains a module with that name.

PEP 517 defines a frontend/backend hook interface. PEP 518 defines build-system requirements. PEP 621 standardized core project metadata in pyproject.toml, now maintained in PyPA specifications. PEP 660 adds editable build hooks. These are protocols and data conventions, not a single executable distributed under the name PEP 517.

An older project can still use setup.py as backend input while a modern frontend invokes standardized hooks. A project using pyproject.toml can still execute arbitrary Python build code in its chosen backend. Declarative syntax is not a sandbox. The local app never invokes a backend selected by editor input; it parses and explains the input only.


## backendcontract | Frontend and backend meet through hooks, not imports of application code
A build frontend needs an implementation that knows how to turn a project's source into artifacts. PEP 517 makes this a hook contract so the frontend can work with multiple backends. The frontend supplies an output directory and configuration settings; the backend returns an artifact filename and writes the artifact there. Configuration settings are backend-defined inputs, distinct from core project metadata.

get_requires_for_build_wheel can supply additional build dependencies. prepare_metadata_for_build_wheel can provide dist-info metadata before the full wheel build. If an optional metadata hook is absent, a frontend may build a wheel and extract metadata through an allowed fallback. build_wheel constructs the actual wheel. build_sdist constructs a source archive. Editable installs use corresponding PEP 660 hooks when supported.

This protocol does not require importing the application's main package to learn every field. A backend may still execute project code for dynamic metadata or extension building. Therefore a build can run arbitrary code even when the frontend only invokes standardized hooks. Build isolation is an availability/configuration mechanism, not a hostile-code sandbox.

The source explorer includes setuptools.build_meta and pip's build/installation code. Read the function signature, look at where source/output directories come from, and distinguish frontend handling from backend-specific commands. A log line beginning Building wheel does not imply pip itself implements package discovery.

The direct hook experiment and the actual PyPA build frontend experiment are both retained. One proves the hooks can produce artifacts under installed tooling; the other proves an isolated frontend can build an sdist and then a wheel with the supplied offline backend. They answer overlapping but different questions.

## metadatafiles | Distribution metadata has multiple consumers
METADATA stores distribution identity and requirement declarations using the core metadata format. Requires-Dist can contain conditional requirements for extras or environment markers. Provides-Extra advertises an extra. Those fields describe installation requirements; the ordinary import statement does not resolve missing dependencies from METADATA on demand.

WHEEL identifies the wheel format version, generator information, root placement and compatibility tags. A wheel filename also encodes tag information. An installer evaluates compatibility before installation, while an extension loader may encounter missing native libraries later. A compatible filename does not prove all runtime dependencies are present or correct.

RECORD is a CSV manifest of paths, hashes and sizes with special treatment for its own entry. The installer's installed record can differ from the archive's record after script rewriting and installation metadata additions. Checking one archive member's hash against RECORD establishes byte consistency for that member under that record, not trust in the publisher.

entry_points.txt stores named entry-point groups and object references. importlib.metadata can read these without importing the target application; loading/calling an advertised object crosses into executable code. direct_url.json records a direct installation origin and editable state where applicable. INSTALLER records installer identity. REQUESTED can mark an explicitly requested install. Not all of these are backend-produced wheel members.

Use the wheel explorer for original archive bytes, and evidence/lifecycle.json for installed direct_url.json, entry points and RECORD. Use evidence/installed-files.json for actual paths added to the clean environment. Never infer the final filesystem solely from a screenshot of the source checkout.

# E | configuration | pyproject.toml is data consumed by tools

## toml | Parsing is separate from meaning
TOML expresses typed values and tables. A parser turns `[project]` into a nested mapping and an array of requirement strings into a list. Dotted table headers establish nested dictionaries. Quoted strings, booleans, arrays and inline tables have distinct syntax. Duplicate keys/tables that violate the format produce a parse error before any build semantics are considered.

CPython does not automatically read pyproject.toml during ordinary import or script execution. tomllib is a standard-library parser available in your Python 3.12 environment; code must call it to parse a file. Pip, a backend, pytest, mypy and Ruff each read the portions relevant to their responsibilities. TOML parse success does not validate a backend's configuration schema.

```python
import tomllib
with open('pyproject.toml', 'rb') as f:
    data = tomllib.load(f)
print(data['build-system']['requires'])
print(data.get('tool', {}).get('setuptools', {}))
```

The explorer sends text to the local server's tomllib and returns the real parsed data, with bounded schema checks and an explicitly simplified artifact preview. Unknown fields are not evidence of correctness. No build, install, network access or arbitrary user code runs through this API.

## buildtable | Build requirements and backend import
[build-system].requires declares distributions needed to execute the backend, using requirement strings. It does not declare application runtime requirements. build-backend is a Python object reference such as `setuptools.build_meta`, not a distribution name or shell executable. The frontend makes build requirements available then imports the named backend in the build context.

A missing named backend normally yields a backend import failure. An impossible requirement can fail while provisioning the build environment before the backend loads. Do not diagnose both errors as missing application dependencies. A present [build-system] table must supply valid requires. A pyproject file used only for tool settings need not declare a build system; frontend fallback rules and supported legacy projects must be checked against the frontend version rather than represented as universally invalid.

backend-path supports in-tree backends with relative paths constrained to the source tree. These paths affect loading the backend, not the installed application's sys.path. An in-tree backend is executable project code, not something the browser should import just to preview an edited file.

PEP 517 backends can request additional build dependencies through hooks. Static requires is therefore not necessarily the complete build dependency set. `--no-build-isolation` moves responsibility for providing those requirements to the caller; it is not a general fix for a broken declaration.

## metadata | Project metadata and dependency declarations
[project] supplies standardized metadata consumed by a supporting backend and represented in distribution metadata. name identifies the distribution; version can be static or declared dynamic. The backend must provide required dynamic fields, and declaring a field both statically and dynamically is an error. A dynamic declaration delegates computation; it does not mean the application can change installed metadata by editing a constant at runtime.

requires-python declares supported interpreter versions. It does not download or switch the running Python automatically. dependencies declares runtime distribution requirements. optional-dependencies maps extra names to additional runtime requirements selected by requests such as `.[dev]`. Extras are published metadata; a dependency group is local workflow configuration and is not embedded as a published extra merely because it is called dev.

readme can identify a file and optional content type; the file needs to be available when the backend prepares metadata. description is a short summary. [project.scripts] maps a command name to `module:object`; installation generates a wrapper which imports and calls the object later. Changing scripts or requirements normally needs reinstalling even in editable mode.

The field reference panel covers defaults, ownership, omissions, failures and verification. A backend may support additional metadata or tool-specific fields beyond the examples; the panel is a practical reference, not a claim to validate every current schema extension.

## discovery | Discovering files is not resolving dependencies
For the specimen, `[tool.setuptools.packages.find] where = ['src']` tells setuptools where to search for import packages. A distribution name in [project] does not tell it which Python files to include. include and exclude match package names, and namespace discovery changes whether directories without __init__.py can count. Package directory mappings tell the backend where package names map to filesystem locations.

A wrong root may discover no intended packages or a name you did not intend. With setuptools 84.2.1 the recorded runs show two outcomes: a root that does not exist stops the build, and an empty root builds a wheel that holds only dist-info files. Installing that wheel succeeds while `import trace_probe` fails. Test the built artifact instead of treating a zero pip exit code as import proof. Flat-layout automatic discovery applies extra safeguards and exclusions; explicit discovery differs. The explorer's actual finder result uses the recorded installed setuptools, not the learner's unobserved version.

Package data is non-code content associated with a package. MANIFEST.in, include-package-data, package-data and sdist inclusion interact differently across layouts and backend versions. A resource available in an editable checkout may be missing in a wheel. `importlib.resources` plus a clean installed-wheel test exposes this class of bug. Inspect both sdist and wheel rather than infer one from the other.

Pytest, mypy and Ruff read [tool.*] sections under their own schemas. A strict mypy flag does not enforce runtime validation, and a pytest testpaths setting does not install the package. Configuration ownership is why fields with similar-looking syntax can act at completely different phases.


## tomlstructures | A dotted table is a nested mapping, not a Python import
TOML dotted names and Python dotted imports look similar but belong to unrelated protocols. `[tool.setuptools.packages.find]` creates nested tables below tool → setuptools → packages → find. The TOML parser constructs that data without loading setuptools. The backend later assigns semantic meaning to the table.

```toml
[tool.setuptools]
package-dir = {"" = "src"}

[tool.setuptools.packages.find]
where = ["src"]
include = ["trace_probe*"]
exclude = []
namespaces = false
```

The empty-string key in package-dir is intentional and quoted. Hyphens are permitted in many TOML bare keys; accessing the parsed mapping uses a string key rather than Python attribute syntax. Strings such as ">=3.12" remain strings until a tool parses their requirement semantics. A TOML date is a date value, which is why the API explicitly serializes date/time values for the browser.

A dotted key and a later table declaration can conflict if they redefine the same value inconsistently. An unquoted value that is intended as a string can fail parsing or be interpreted with another TOML type. Keep parse validity, schema validity, tool support and correct engineering intent as four separate checks.

The inspector supports a bounded subset of the backend's settings. It parses package-dir and tool configurations but does not apply every possible mapping, dynamic metadata provider or data-selection rule. It shows warnings rather than treating the metadata preview as a real backend build. For full behavior, change a disposable specimen and inspect an actual built wheel.

# F | lifecycle | Build and install, with observable artifacts

## localinstall | Trace `python -m pip install .`
The shell selects python; -m resolves pip; pip parses the local path and identifies project/build configuration. For a build-requiring project, pip provisions backend requirements in an isolated build context unless isolation is disabled. The backend is loaded through the hook interface, may report additional build requirements, and prepares metadata or builds a wheel so metadata can be inspected.

Runtime dependency resolution uses the project's distribution metadata. Pip selects compatible candidates from configured sources and may need several candidates' metadata before finding a consistent set. After resolution it obtains or builds wheels and installs them into the target interpreter's scheme. Frontends can interleave metadata acquisition and resolution; this description is not a guarantee of one universal subprocess order.

Build isolation separates build-tool availability from the target environment; it is not OS security isolation and not a promise that every backend process uses a wholly separate interpreter binary. The inspected pip BuildEnvironment manages temporary prefixes and import-path/environment handling. Build code still runs with the current user's OS permissions.

Wheel installation copies/spreads files into scheme locations, handles .data directories and scripts, and writes installation metadata. RECORD lists installed paths with supported hashes/sizes; its own entry has no hash/size. direct_url.json records direct-origin information when applicable; it is installer metadata, not necessarily inside the backend-produced wheel. Uninstallation uses installed records and has limits for files not tracked by the installer.

Inspect the lifecycle experiment's before/after file sets and its wheel archive view. Compare METADATA, WHEEL, RECORD and entry_points.txt. Metadata describes requirements; the runtime loader does not read every Requires-Dist line on every import.

## editable | Trace `python -m pip install -e .`
PEP 660 defines editable hooks including get_requires_for_build_editable, prepare_metadata_for_build_editable and build_editable. Hook availability and fallback paths vary; do not assume every backend supports editable installation. The editable wheel is an intermediate communication artifact for installation, not a wheel to publish as the distributable release.

A backend can expose the source tree through a .pth path, an import hook or linked files. Setuptools chooses strategies based on configuration; strict editable mode can create an auxiliary link tree. The included real editable wheel shows what the inspected backend produced for this specific src-layout specimen, not all editable installs.

Editing an existing pure-Python source file normally affects a future fresh import without reinstalling. An already-loaded module stays in sys.modules; a fresh process is the cleanest experiment. New files, compiled extensions, dependencies and script metadata can require rebuilding/reinstalling. Deleting or moving the source tree can leave installed metadata and wrappers pointing at missing content.

Editable convenience can hide package-data or discovery mistakes. Release verification should also build a regular wheel, install it in a clean environment and run from outside the checkout. The specimen provides a resource check and console-entry test for exactly that boundary.

## buildfrontend | Trace `python -m build` and compare artifacts
The PyPA build frontend normally creates an sdist and then builds a wheel from that sdist, testing whether the source archive contains sufficient inputs. It can target only one format. It uses backend hooks and isolated build dependencies by default. Building a wheel directly from the checkout may succeed while building it from the sdist fails due to missing files.

The first lifecycle uses setuptools hooks directly and records that path separately. A second experiment runs the actual PyPA build frontend 1.6.1 with pyproject_hooks 1.3.3, using default isolation and a controlled offline wheelhouse. Its captured stderr shows an sdist build followed by a wheel build from that sdist. Both paths are measured; they must not be conflated with each other.

A native extension build adds compiler, headers, linker and platform-library requirements. Build dependencies in pyproject.toml can describe Python distributions but do not automatically provision every OS development library. Source compilation can fail even when Python dependency resolution succeeds. Record compiler and system versions in addition to the Python lock.

## indexes | Trace `pip install some-package` and compatibility
For an index requirement, pip interprets the normalized project name and version/marker/extra constraints, queries configured candidate sources and evaluates compatible versions and files. Wheel tags encode Python, ABI and platform compatibility. `py3-none-any` indicates a broad pure-Python artifact, but Requires-Python and runtime requirements can still reject a target interpreter.

A cp312-specific native wheel is not automatically compatible with PyPy or another CPU architecture. An abi3 wheel declares stable-ABI compatibility under its supported range; platform and minimum interpreter constraints still matter. manylinux tags describe a portability contract and do not mean every Linux host supports every wheel. `python -m pip debug --verbose` exposes the actual target's supported tags.

When no acceptable wheel exists, a source candidate may be selected and built if policy permits. `--only-binary=:all:` deliberately forbids that fallback. A cache hit changes what is downloaded or built but does not prove that an offline machine has all needed artifacts. Prepare a wheelhouse for the actual target environment and test it with --no-index.

`python -m pip install '.[dev]'` selects the current project and its dev extra. It still installs the project, declared runtime dependencies and transitive dependencies. Quoting avoids shell glob interpretation. A constraints file restricts candidate choices but does not by itself request installing every named distribution.


## dataflow | Compare build-time, install-time and import-time state
Start with three filesystem snapshots: source checkout, built wheel and installed environment. The source contains configuration and files a backend may select. The wheel contains selected installation artifacts and dist-info metadata. The environment contains installed package files, generated wrappers and installer-added records. The runtime then contains module objects and mutable namespaces that are not themselves stored inside the wheel.

A file can exist in the checkout yet be missing from a wheel. A module can remain usable through an existing reference after its source path disappears. An installed metadata version can remain unchanged after editable source edits. These are consequences of different state owners and lifetimes, not inconsistencies in Python.

A fresh process removes the sys.modules cache as a variable. A clean venv removes unrelated installed distributions as a variable. Running from a directory outside the checkout removes accidental source-path visibility. A regular wheel install tests artifact completeness. Each control isolates one boundary; none alone proves the whole lifecycle.

The lifecycle script uses a temporary project copy and temporary target venv. It records the initial and final file sets, runs the specimen's tests away from its checkout, verifies the packaged resource, invokes the generated command, and checks dependency metadata. Then it contrasts source modification under regular and editable installation in fresh processes.

For release work, include native dependencies and supported platforms in your verification plan. This specimen is pure Python and has one small runtime requirement. Its clean install does not prove that a compiled extension, external service or system library would be reproducible with the same declarations.

# G | resolution | Dependencies and reproducibility

## graph | Requirements are edges with conditions
A direct requirement is declared by the requested project or command; a transitive requirement comes from a selected candidate's metadata. Edges can depend on extras and environment markers such as python_version or sys_platform. Evaluating those conditions changes the graph for a target interpreter/platform. Build and runtime graphs also differ; resolving one does not prove the other is complete.

Version specifiers are constraints, not simple lexical string comparisons. PEP 440 defines ordering, compatible release clauses, prerelease handling and more. Use packaging.Version and SpecifierSet in real tooling. The browser resolver deliberately supports only integer versions and comma-separated comparison clauses so its search is transparent. It rejects unsupported syntax instead of pretending to implement PEP 440.

Resolving means finding a candidate assignment satisfying all active constraints. Choosing the newest version greedily can fail when another selected project imposes an older bound. Backtracking revisits earlier choices. A dependency cycle is not inherently inconsistent: A requiring B and B requiring A can have a finite, satisfying assignment. Infinite recursion in a naive traversal is an algorithm bug, not proof that all cyclic dependencies are illegal.

The resolver explorer logs candidate selection, rejection and backtracking with a fixed tiny catalog. Changing bounds demonstrates why a solution changes. It omits real index fetching, metadata costs, extras, marker evaluation and pip's heuristics. Its output is a simplified simulation, never a pip execution log.

## lock | Declared intent, resolved snapshot and reproducibility
pyproject dependencies describe acceptable requirements for a reusable project. requirements.txt is a pip input format that can include pinned versions, options, URLs or references. Constraints narrow selections. A lockfile records a resolved plan with tool-specific or standardized semantics; it is not interchangeable with any file called requirements.txt.

Pinning exact versions reduces candidate drift but does not pin the interpreter, OS libraries, source build outputs, indexes or every artifact hash. A version can have multiple wheels for different platforms. Hash verification constrains accepted artifact bytes; it does not prove trusted authorship or deterministic compilation. A complete offline wheelhouse must include transitive and build requirements appropriate to its intended operations.

`pip freeze` reports much of an installed environment. It may include unrelated packages and omit aspects of provisioning, source integrity, platform assumptions and selected extras. It does not recover the original top-level intent. Pair declared intent with an appropriate resolved artifact plan, Python/platform metadata and clean verification.

PEP 735 dependency groups and PEP 751 pylock.toml are standardized specifications now maintained by PyPA. Tool support evolves. The source links were checked during this build; this lab does not promise that a pip version on your machine can consume every current format. Consult `python -m pip --help`, the exact tool documentation and recorded version before choosing commands.

## tools | Compare pip and uv by observable responsibilities
pip primarily provides installation and resolution commands; related PyPA tools can supply builds or lock generation/export workflows. uv supplies a pip-compatible command family as well as a project workflow, Python management and its own lockfile. Command compatibility does not mean the same resolver internals, default policies or lockfile semantics.

A project workflow using uv.lock and sync can apply a recorded resolution; a pip workflow can install a hash-checked requirements export or compatible standardized plan when supported. Both still need compatible interpreters and artifacts. Choose based on required workflow and supported targets; speed claims require an actual controlled benchmark. This project did not execute or benchmark uv.

To compare fairly, fix the input project, target Python/platform, candidate source, cache state and artifact availability. Inspect chosen versions, hashes, markers and installed metadata. Measure cold and warm paths separately. Resolver wall time includes network and metadata behavior, so one timing cannot isolate algorithm quality.

Sources: official pip repeatable-installs documentation; PyPA dependency-groups/pylock specifications; official uv resolution and lockfile documentation. These are supplementary tooling comparisons, not changes to the Zero-to-FDE sequence.


## markers | Evaluate requirements for a target, not just a machine name
An environment marker is a boolean expression attached to a requirement. It is evaluated against environment fields such as python_version, python_full_version, implementation_name and sys_platform. A package's active dependencies can differ across Python versions even when the same top-level requirement string is used.

```python
from packaging.markers import Marker
from packaging.requirements import Requirement
from packaging.tags import sys_tags

marker = Marker('python_version < "3.13" and sys_platform == "linux"')
for version in ['3.12', '3.13']:
    print(version, marker.evaluate({'python_version': version, 'sys_platform': 'linux'}))
requirement = Requirement('example[fast]>=2; python_version < "3.13"')
print(requirement.name, requirement.extras, requirement.specifier, requirement.marker)
print(list(sys_tags())[:5])
```

The synthetic example requirement is parsed only; no real distribution named example is installed. The marker evaluator merges supplied fields with default environment information, so control all fields relevant to the expression when constructing a target comparison. The displayed supported tags describe the actual running interpreter, not a universal Linux target.

Extras can activate additional dependency edges. Selecting an extra does not isolate it from the base requirements, and an extra name belongs to the requested distribution. Dependency groups describe local provisioning intent instead of publishing those requirements as that distribution's extras. A lock workflow needs a defined target set and marker semantics to represent these conditional graphs faithfully.

The browser integer resolver intentionally omits markers and extras. It isolates candidate choice and backtracking. Use this packaging-library probe to examine real grammar and target evaluation, then a real installer to test availability and compatibility. Mixing those evidence layers would falsely suggest that a three-node simulator implements pip.

# H | integration | Investigate one original package end to end

## specimen | A package small enough to inspect completely
trace-probe-lab is an original specimen, separate from the learner's Note Store. Its src/trace_probe package evaluates version constraints with the runtime distribution packaging. It includes a text resource, typed functions, a console script and optional dev requirements. The tests cover version bounds and the installed resource.

The investigation is source → configuration → discovery → metadata → wheel → installation → import → CLI execution. Open both regular and editable wheels and compare archive paths. Check whether source is copied or exposed through a reference. Then inspect installed direct_url.json and generated scripts to separate backend artifacts from installer additions.

`python experiments/lifecycle.py` creates disposable build/install environments, records command results and retains actual artifacts. It intentionally uses installed setuptools hooks without build isolation and downloads no runtime dependencies. It builds a tiny local packaging wheel from the installed distribution for offline use; that reconstructed fixture is labeled as such and is not an upstream PyPI wheel.

The actual `python -m build` frontend with default isolation is measured separately in evidence/build-frontend.json. The pip frontend isolation path is measured by pip wheel; an unrecorded pip install . invocation is not claimed as executed. No success is claimed for commands not captured in evidence. This distinction lets you inspect real lifecycle artifacts without confusing one controlled path with every frontend policy.

## investigations | Break one boundary at a time
A useful failure experiment controls one variable and states which observation can disprove the hypothesis. If installation succeeds but import fails, inspect package discovery and wheel contents before changing sys.path. If metadata preparation fails, application code may not have been imported at all. If a CLI fails while python -m works, inspect the wrapper's shebang and entry-point target.

The failure laboratory provides mechanisms, independent predictions, small change instructions and verification commands. Commands are recipes for disposable copies; they do not execute simply because a scenario is opened. Keep stdout, stderr, exit status, versions and current directory. A diagnosis is stronger when a controlled change fixes the predicted boundary and leaves unrelated behavior stable.

The existing course progress remains unchanged by reading this companion. It contains no assignment submission, grading or course-completion system. Return to the pending pyproject diagnostic in the ChatGPT Project after investigating. Technical evidence from this assistant-built app is not evidence of the learner's independent implementation.

