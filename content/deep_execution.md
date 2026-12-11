# CPython execution and memory: follow the actual state

This chapter is original supplementary material for the engineering lab. The implementation baseline is **CPython v3.12.3**. The operating-system examples assume an ordinary Linux process; register examples use the x86-64 System V ABI where explicitly stated. A Python language rule, a CPython implementation choice, a Linux interface and a schematic drawing are different kinds of statement. The source walkthrough records identify the exact files inspected. Measurements identify the interpreter that produced them.

The question throughout is: **what state has to exist for the next operation to happen, who owns that state, and what observation distinguishes this mechanism from a plausible alternative?** Reading a source excerpt does not prove that the excerpt ran during a particular command. A shell trace does not expose every interpreter operation. Several complementary observations are necessary.

### A01 — Establish the layers before following a command

#### Prerequisites and vocabulary

An executable file contains bytes in a format an operating system can load. A process is a running program context with an address space, kernel-maintained attributes and references to resources. A thread is a schedulable execution context within a process; it has register state and a native stack. A Python interpreter is runtime machinery inside a process. A Python frame is interpreter-managed execution state for a Python code block. These entities have different lifetimes and must not be substituted for one another.

A source file contains characters under an encoding. A parser consumes tokens derived from those characters. A code object contains compiled Python execution information. Bytecode is a CPython instruction representation consumed by native interpreter code. Machine instructions are instructions the hardware executes. A TOML configuration file is data read by the tool that assigns it meaning; its field names are not Python bytecodes or Linux system calls.

| Entity | Concrete representation | Principal consumer | Observation |
| --- | --- | --- | --- |
| Shell command | Parsed shell words and redirections | Shell implementation | `type -a`, shell tracing, selected executable |
| ELF executable | File header, program headers, native code/data | Linux executable loader and dynamic linker | `readelf -h -l`, mappings |
| Python source | Encoded text | Tokenizer/parser/compiler | Source bytes, tokens, AST |
| Code object | `PyCodeObject` with names/constants/instructions | CPython evaluator | `co_consts`, `co_varnames`, `dis` |
| Interpreter frame | `_PyInterpreterFrame` | CPython evaluation machinery | Pinned C definition, debugging/introspection |
| Python object | Type-specific C layout beginning with an object header | Object implementation/type slots | Type definition, identity, size and controlled probes |
| Build configuration | TOML values parsed into mappings | Build frontend/backend or named tool | Parsed values and consuming source |

This separation already answers an important engineering question. The CPU does not execute `LOAD_FAST` as a native opcode. CPython's compiled evaluator executes native instructions which decode and implement `LOAD_FAST`. If an extension performs arithmetic in C, the CPU runs its native instructions directly through the extension calling interface; this is not the same path as evaluating a Python function body instruction by instruction.

#### A controlled starting specimen

Use a disposable file containing:

```python
def increment(x):
    return x + 1

answer = increment(7)
print(answer)
```

Do not start by tracing a framework server, which introduces imports, logging, event-loop behavior and network resources. For each expansion of this specimen, state whether the new observation concerns process startup, compilation, invocation, object operations or output. The goal is to attach an unfamiliar implementation detail to a concrete transition you can explain.

### A02 — The shell prepares arguments and resource destinations

#### Actor, input and state

The shell consumes command text under its own grammar. For `python script.py`, parsing establishes words; expansion and command resolution establish what will be invoked. A name might identify an alias-expanded command, function, builtin, cached command location or executable found through PATH. PATH is an environment variable whose directory entries participate in an external-command search. It is not the interpreter's `sys.path`.

```bash
type -a python
command -v python
python -c 'import sys; print(sys.executable)'
```

These observations answer related but distinct questions. `type -a` exposes shell-visible definitions and candidates. `command -v` exposes what that shell resolves under its rules. `sys.executable` is reported by the interpreter that actually started. A symlink can give an invoked path whose real target differs; neither string alone describes all environment configuration.

Redirections are processed by the shell before the new Python program begins. If stdout is redirected to a file, Python inherits the resulting descriptor destination. The application does not need to parse the shell's `>` syntax. File descriptor 1 is a small process-relative handle referring through kernel structures to an open-file description; it is not the file's absolute pathname stored in every Python print call.

#### Process creation versus program replacement

A conventional interactive shell commonly launches an external command in a child and waits for it. Linux offers multiple implementation paths and shells can optimize special cases. Do not turn the common fork/exec description into a universal promise for every shell command, pipeline or builtin.

The essential program-replacement interface is `execve(path, argv, envp)`. The caller supplies an executable path, argument strings and environment strings. On success the old program image is replaced and the call does not return into the old instruction stream. The PID remains the PID of the calling process. The address-space contents change; not every process attribute is reset. Descriptors lacking the close-on-exec flag can survive the replacement. Descriptors marked close-on-exec are closed.

| Boundary | Before | After a successful external-program launch |
| --- | --- | --- |
| Shell resolution | Word `python` | Selected executable path or other command kind |
| Child creation, when used | Shell process | Separate process context to run external command |
| `execve` | Caller running shell/launcher code | Same PID running newly loaded executable image |
| Descriptor inheritance | Prepared descriptors | Non-CLOEXEC destinations remain available |
| Environment transfer | Launcher's mapping | New program receives supplied string vector |

An ENOENT from execve means an executable path or required interpreter path could not be found; it does not mean Python searched for your import and failed. An EACCES can occur before Python initialization. If the executable starts but the script is absent, CPython itself can report that it cannot open the file. These failures occur at different boundaries.

#### Verification and limits

The local `strace` recipe can expose process-related calls and file/mapping operations. The workspace that produced the original evidence denied ptrace, so A16 claims no syscall trace. A later workspace (11 December 2026) permitted tracing an ordinary child; A18 to A22 record those traces for the distribution's release interpreter. On a local Linux machine that permits tracing an ordinary child, preserve stderr and the selected executable version. Do not weaken a tracing protection to obtain a teaching artifact. A shell's own tracing output exposes shell operations, not a full kernel or CPython execution trace.

### A03 — Linux loads ELF segments; the linker resolves native dependencies

#### What is in the executable?

ELF is a binary file format. Its header identifies properties including class, machine architecture and entry information. Program headers describe regions relevant to loading. Section headers organize regions relevant to linking, symbols, relocation information and debugging. A section is not automatically a separate virtual-memory mapping. Several sections can lie within one loadable segment; some sections have no runtime mapping at all.

For a conventional dynamically linked executable, PT_INTERP identifies the userspace dynamic linker. PT_LOAD entries describe file-backed loadable regions, their virtual-address relationship, file sizes, memory sizes and access flags. If a segment's memory extent exceeds its file extent, the additional memory represents zero-initialized storage rather than bytes copied from beyond the file. Mapping alignment and page boundaries constrain the actual loader operations.

```bash
python -c 'import sys; print(sys.executable)'
readelf -h /actual/path/printed/above
readelf -l /actual/path/printed/above
readelf -S /actual/path/printed/above
```

The path is an input to replace using the measured result, not a guessed system-Python location. Inspect the program-header mapping of sections and compare it with section listings. A stripped release executable can lack useful source-level symbols while remaining runnable. Debug information helps a debugger; it is not required for every machine instruction to execute.

#### Dynamic linker state and side effects

The dynamic linker is executable userspace code. It maps required shared objects, processes relocation information and connects symbol references under the platform's dynamic-linking rules. The exact set of loaded libraries depends on how CPython was built and what extensions are imported later. Some executables use a shared libpython; others contain more interpreter implementation in the executable. Inspect program dependencies and mappings rather than asserting one build scheme.

On x86-64, a call to an external symbol may pass through procedure linkage machinery; dynamic resolution and binding policy determine the details. A disassembly containing a PLT call is evidence about that linked artifact. It does not imply that all Python calls dispatch through the PLT, and a PLT entry is not a Python frame.

After linker/runtime startup, the C entry point invokes CPython's command-line entry. In the inspected `Programs/python.c`, the non-Windows path calls `Py_BytesMain(argc, argv)`. That is a source-backed relationship. Reaching it dynamically requires a compatible executable/debugger trace or an instrumented build, not merely seeing the symbol in a text file.

#### Failures you can locate

An unavailable ELF interpreter can make launch fail before CPython has any opportunity to print a Python exception. A missing shared library can fail in dynamic linking. An extension imported much later can introduce another linker failure even when the base interpreter started normally. A machine/ABI mismatch is different from an exception raised by a Python module body.

Never run `ldd` on arbitrary untrusted binaries merely because it looks like a text-inspection command. For this lab, inspect only the known interpreter or locally compiled specimen. `readelf` and `objdump` can provide useful file information without launching the program itself; executing the C specimen is a separate recorded action.

### A04 — Virtual addresses, page tables and resident memory explain different observations

#### Refresher: covered in the Memory Systems Lab

Address translation, page tables, the TLB, page faults, demand paging, file mappings, copy-on-write and fault costs are taught with measured runs in the Memory Systems Lab (`memory_end_to_end.html`, commit `d336063`): III.03 *A process's address space* (`#vm-space`), III.07 *The page walk* (`#vm-walk`), III.08 *The TLB: a cache of translations* (`#vm-tlb`), III.14 *Page faults: what the CPU reports* (`#vm-faults`), III.15 *Demand paging and the zero page* (`#vm-demand`), III.16 *File mappings, the page cache and major faults* (`#vm-files`), III.17 *fork and copy-on-write* (`#vm-cow`) and III.19 *What a page fault costs* (`#vm-cost`). Read those for the mechanism. The four facts this chapter relies on:

- Every address a Python process prints (`id()`, a GDB pointer, a line of `/proc/self/maps`) is a virtual address in that process; ASLR moves mappings between runs.
- Mapping memory reserves address space; physical pages arrive on first touch through minor faults, or major faults when file data must be read.
- RSS counts resident pages, not reachable Python objects.
- A `free()` in user space returns memory to the kernel only when an allocator decides to unmap or trim a whole region.

#### Python bridge: which layer issues the mapping

What the Memory Systems Lab does not cover is which CPython layer causes each mapping. For a release CPython 3.12.3, A21 measures it: small objects come from 1 MiB pymalloc arenas created with `mmap`, medium requests from glibc's `brk` heap, and large requests from their own `mmap`. A18 shows that the first arena is mapped during interpreter initialisation, before any user code.

| Quantity | Describes | Does not directly establish |
| --- | --- | --- |
| Virtual mapping size | Reserved/mapped address ranges | All pages resident or privately backed |
| RSS | Resident pages under OS accounting | Bytes reachable through one Python variable |
| `sys.getsizeof(x)` | Object's reported shallow size, including applicable GC overhead | Complete retained object graph or allocator arena ownership |
| `tracemalloc` | Selected Python allocation traces | Total native allocations, RSS or physical-page ownership |
| Fault counters | Fault events accounted to the process | A deterministic count per Python source line |

#### Controlled observation

Use a fresh process that records resource usage, allocates a large bytearray, touches a byte at fixed page intervals and records resource usage again. Record page size rather than hardcode 4096. Keep the array alive through the second observation. Compare allocation and touching, then repeat under a new process. The result can reveal additional faults, but it is not a clean physical-page allocation oracle because allocators and zeroing behavior may already touch memory.

The exact-runtime probe included with this module captures a fixed version of that experiment with its environment. It never writes `/proc/pagemap`, adjusts kernel restrictions or claims that mappings are page-table dumps. The native memory map remains useful even without privileged physical-frame information.

### A05 — CPython initialization constructs an interpreter before your script runs

#### Data structures and ownership

`PyConfig` is a C configuration structure accepted by CPython initialization APIs. It is not an environment variable and not a module automatically imported from the working directory. The command-line startup path constructs configuration from arguments, environment and platform rules. An embedding program can initialize configuration through C APIs, so ordinary CLI assumptions do not cover every embedded interpreter.

The inspected `Py_InitializeFromConfig` in `Python/pylifecycle.c` first ensures runtime initialization, then calls `pyinit_core`, obtains the initialized interpreter's configuration and conditionally calls `pyinit_main`. Failures are carried as `PyStatus`. A failure at this phase need not be an ordinary Python exception in your script because the machinery needed to run the script is still being established.

A runtime contains process-level CPython runtime state. An interpreter has interpreter-specific state such as its module dictionary, builtins and configuration. A thread state connects an executing thread to an interpreter and carries information needed for execution, exception state and interpreter-managed frame data. These structures are C objects with internal invariants, not interchangeable Python mappings.

In CPython 3.12, the common standard interpreter build still uses a GIL. One should not silently borrow free-threaded implementation details from newer experimental/build configurations. Subinterpreters and the 3.12 per-interpreter-GIL work also require care: an extension's state and compatibility determine whether it can participate safely. Merely creating two interpreters does not make arbitrary extension globals isolated.

#### Startup paths and script selection

After initialization, `Py_RunMain` calls `pymain_run_python`. In `Modules/main.c`, the latter updates path configuration, considers whether the requested path is an importable directory/ZIP containing `__main__.py`, adjusts the first path entry when appropriate, then selects command, module, file or stdin execution.

This ordering matters. Your script does not begin before all startup imports and site processing. A startup error can originate in installation/path setup or executable `.pth` processing before the first line of your file. Conversely, a missing script file is discovered in the file execution path after an interpreter has already initialized.

| Request | Selected high-level branch | Important context difference |
| --- | --- | --- |
| `python -c '...'` | `run_command` | String code; command-mode path rules |
| `python -m pkg.tool` | `run_module` | Import-based resolution and package context |
| `python script.py` | `run_filename` | Script file and script-directory path handling |
| No command/file | stdin branch | Interactive or noninteractive stdin behavior |

The v3.12.3 source checks safe-path configuration before adding a computed path-zero entry. Flags such as `-I`, `-E`, `-S`, `-s` and `-P` affect different dimensions. Their spelling similarity is not evidence that they are synonyms. Observe `sys.flags`, selected prefixes and path values in separate fresh subprocesses.

#### Version-sensitive boundary

For the 3.12 baseline, virtual-environment prefix adjustment involves site processing. Python 3.14 moved prefix handling earlier into path initialization. As a result, examples using `-S` inside a venv cannot be copied between those versions without explaining the changed owner/order. Source pinned to v3.12.3 and output from an exact 3.12.3 runtime are the strongest evidence for this module; later-runtime output must keep its printed version.

### A06 — Opening the script, parsing and compilation have separate failure contracts

#### File-to-AST source path

For ordinary source-file execution, `pymain_run_file_obj` opens the selected file in binary mode, performs checks and calls `_PyRun_AnyFileObject`. It reports inability to open the file itself; that differs from an application's later `open()` operation failing. In `Python/pythonrun.c`, the simple-file path proceeds through `pyrun_file`. That function creates a `PyArena`, calls `_PyParser_ASTFromFile`, closes the file when requested, then runs a module AST if parsing succeeded and frees its arena.

An arena here is a compiler/parser-lifetime allocation facility. It is not synonymous with a pymalloc arena used for many small Python object allocations. Reusing the word without identifying the component is a source of confusion. The compiler's arena groups temporary parser/AST resources under a lifetime useful for compilation; pymalloc's arena belongs to another allocation subsystem.

#### Tokenization and parsing

The tokenizer interprets source bytes under Python's encoding rules and produces tokens. Logical-line handling, indentation tokens and string-literal syntax belong at this level; an identifier's runtime value does not. The parser recognizes grammar structure and builds an AST representation. The PEG parser implementation in the pinned Parser files is CPython-specific machinery implementing Python syntax. An AST names syntactic relationships, not the final machine registers used to run them.

```python
import ast
import io
import tokenize

source = 'def add_one(x):\n    return x + 1\n'
for token in tokenize.generate_tokens(io.StringIO(source).readline):
    print(tokenize.tok_name[token.type], repr(token.string), token.start)
print(ast.dump(ast.parse(source), indent=2))
```

Predict how a missing colon differs from passing a string to add_one. The missing colon prevents a valid function-body AST/code object from being produced. The string argument can reach runtime binary-operation semantics after the same source compiled successfully. Another case, using `nonlocal` without an eligible enclosing binding, demonstrates that not all compilation checks are purely token/grammar recognition.

#### AST-to-code compiler path

`run_mod` calls `_PyAST_Compile`. The opening comment in `Python/compile.c` identifies its major passes: future-statement processing, symbol-table construction, instruction generation, control-flow graph/optimization work, and assembly into final code. This is more precise than describing the entire compiler as a single source-to-opcode loop.

Reading the active implementation adds an important detail to the file’s summary comment: `compiler_setup` merges future/compile flags, selects optimization settings, calls `_PyAST_Optimize`, and then calls `_PySymtable_Build`. Later `optimize_and_assemble_code_unit` performs control-flow optimization, prepares locals-plus metadata, computes required stack depth, resolves jumps and asks `_PyAssemble_MakeCodeObject` to build the code object. AST optimization and control-flow optimization occur at different representations.

The symbol table classifies names according to scope and binding rules. The choice between a fast local, a global lookup and a closure cell is not discovered solely from a value stored in the variable at runtime. Changing an assignment within a function can change how the compiler classifies a name throughout that function, producing UnboundLocalError for an early read that previously used a global.

```python
value = 10

def read_only():
    return value

def local_assignment():
    result = value
    value = 20
    return result
```

Before calling either function, inspect their code names/local variables and disassembly. Explain why moving the assignment changes the read's meaning. The experiment tests compile-time name classification and runtime local initialization together; it does not require guessing from exception text alone.

### A07 — A code object is a description; a function binds it to an environment

#### Concrete fields and lifetimes

A code object holds executable Python-code information: instruction representation, constants, names, local-variable metadata, exception/position information and flags. A function object refers to a code object and carries call-related environment such as globals, defaults and closure cells. Calling `compile` creates a code object; it does not by itself create every global variable described in the source or execute a function body.

```python
import types

source = 'factor = 3\ndef scale(x):\n    return x * factor\n'
module_code = compile(source, '<controlled>', 'exec')
function_code = next(c for c in module_code.co_consts if isinstance(c, types.CodeType))
print(module_code.co_names)
print(function_code.co_varnames, function_code.co_names, function_code.co_consts)
namespace = {}
exec(module_code, namespace)
function = namespace['scale']
print(function.__code__ is function_code)
print(function.__globals__ is namespace)
```

The nested function code exists as a constant before `exec` executes the module. Executing the definition creates the function object and binds the name scale in the module namespace. Calling it later creates execution state and looks up factor under the function's global environment. Rebinding factor in that namespace can affect subsequent calls without rebuilding the same code object.

Two function objects can share one code object while using different global mappings. That possibility demonstrates why code and function objects cannot be the same entity. The full call contract also includes defaults, positional/keyword binding, closures and descriptor behavior when functions become methods. For this chapter, isolate the global-mapping case before adding those dimensions.

#### Frames and exceptions preserve different information

An ordinary synchronous function invocation needs locals and execution position for that invocation. A recursive call shares the same function/code objects but needs a separate frame state. Exceptions can retain traceback frames and therefore retain objects reachable from locals long after normal local-variable lifetimes would have ended. Keeping an exception or traceback for diagnostics can consequently retain significant application memory.

This is an actual ownership question. If a large buffer is bound in a failing function and an exception traceback remains reachable in a global list, deleting another name for that buffer may not release it. The retained frame can still refer to it. A memory investigation should identify the retaining path rather than call every unexpected RSS value a garbage-collector failure.

Generators/coroutines introduce frames that can remain suspended after a call yields or awaits. A frame's lifetime therefore need not fit entirely inside one uninterrupted native call. The owner field in `_PyInterpreterFrame` helps distinguish storage/ownership cases in the implementation. Do not infer all frame storage from the shape of the native C stack.

### A08 — Interpreter-frame layout explains locals, stack and materialized frame objects

#### Inspect the pinned structure

In v3.12.3, `Include/internal/pycore_frame.h` defines `_PyInterpreterFrame`. Important members include a strong reference to f_code, the previous frame pointer, function/global/builtins/local references, an optional frame_obj, instruction-position information, stacktop, return_offset, owner, and the localsplus array. The source comments explicitly identify several strong and borrowed references. That is ownership information an address-only drawing would omit.

The tail `localsplus[1]` participates in variable-size storage conventions; it does not mean an actual call has only one local/stack slot. Code metadata determines the storage needed. `_PyFrame_Stackbase` computes the operand-stack start by adding `co_nlocalsplus` to localsplus. Stack slots share one storage region with local/cell/free-variable slots under the frame's layout conventions.

| Frame component | Meaning | Common mistaken inference |
| --- | --- | --- |
| `f_code` | Code for this execution | Every call recompiles source |
| `previous` | Interpreter-frame linkage | Necessarily identical to a C return-address chain |
| `f_globals` | Borrowed global mapping reference for applicable frames | Globals are copied into each frame |
| `frame_obj` | Optional Python-visible frame object | Eagerly allocated for every call |
| `localsplus` | Slots used for locals and operand stack | One independent Python list object |
| `stacktop` | Offset into frame storage under current conventions | Native RSP register value |
| `prev_instr` | Code-unit position with documented subtleties | Always precisely the last source-line instruction |

`_PyFrame_Initialize` populates fields, sets stacktop to the locals-plus size, leaves frame_obj as NULL and establishes initial instruction/owner state. A Python-visible `PyFrameObject` can be materialized when introspection requires it. The internal frame and its Python wrapper are related, but they are not the same layout or necessarily allocated at the same time.

#### Controlled call-state experiment

Write a function that records `inspect.currentframe().f_code.co_name`, its back frame's code name and selected local values. Call it twice with different arguments. The same code name can appear with different invocation-local state. Do not compare frame object identity after all references have been released and infer that memory addresses cannot be reused; allocator reuse makes that reasoning invalid.

Introspection changes the state being observed. Materializing a frame wrapper and keeping it alive can affect retention. Clear unnecessary frame references after the probe. The accompanying fixed script records values without pretending to expose all internal fields directly through the stable Python API.

#### Native stack versus Python frame stack

CPython 3.11 and later introduced execution paths where ordinary Python-to-Python calls can enter another interpreter frame without a fresh recursive C evaluator invocation for each call. Native stack frames still exist for C execution, but a Python frame chain is not a guaranteed one-to-one map onto native call frames. Extension callbacks and other paths can also cross back into Python. A debugger must identify which stack representation it is showing. A20 measures this on 3.12.3: one evaluator invocation for a chain of three Python frames called from bytecode, and a second invocation, entered through an `<interpreter trampoline>` frame, when `sorted()` calls a Python key function.

### A09 — Trace `increment(7)` through the evaluator, then change the operand type

#### Base execution model

The compact teaching model is:

| Operation | Local slot x | Operand stack, bottom to top | Effect |
| --- | --- | --- | --- |
| Enter frame | reference to int object 7 | empty | Establish invocation state |
| LOAD_FAST x | same reference | reference to 7 | Obtain local value reference |
| LOAD_CONST 1 | same reference | references to 7, 1 | Obtain constant reference |
| BINARY_OP + | same reference | reference to result 8 | Numeric operation consumes operands under implementation ownership rules |
| RETURN_VALUE | frame being exited | result transferred to caller | Unlink/clear callee state and resume caller |

These numbers are values, not literal physical addresses or complete refcounts. The actual compiled instruction stream can include RESUME, cache entries and specialized/fused instructions. The accompanying disassembly records the real stream on its printed runtime. Schematic stack transitions explain semantics; they do not replace that evidence.

In pinned `Python/bytecodes.c`, LOAD_FAST retrieves a local and increments the reference. LOAD_CONST retrieves an entry from co_consts and increments the reference. BINARY_OP can specialize according to a counter/cache and otherwise calls the selected binary operation through `binary_ops[oparg]`, decrements input references and checks whether the result is NULL. A NULL result signals the error path under the C API contract.

RETURN_VALUE in the inspected source sets frame stack state, leaves the Python recursion accounting, unlinks the dying frame before clearing/popping it, advances the caller position by return_offset, pushes the result into caller state and resumes a frame. That source sequence explains why returning is more than printing a value or merely decrementing a program counter.

#### Specialization is conditional execution machinery

After enough compatible execution, the interpreter may select a specialized integer-add instruction. The v3.12.3 BINARY_OP_ADD_INT definition guards exact integer types and calls `_PyLong_Add`. If the guard no longer matches, the machinery can deoptimize to a general operation path. A specialized opcode is not a promise that future operands always have the same type.

```python
import dis

def increment(x):
    return x + 1

for _ in range(20_000):
    increment(7)
dis.dis(increment, adaptive=True, show_caches=True)
try:
    increment('7')
except TypeError as error:
    print(type(error).__name__)
dis.dis(increment, adaptive=True, show_caches=True)
```

Predict the error phase before running. The string input does not cause tokenization or recompilation of the function. It changes the runtime operation/guard behavior. Exact counters, opcode display and threshold details are version/build/observation dependent; do not write a test assuming one universal warm-up count unless the experiment explicitly pins and verifies that behavior.

#### Arbitrary-precision integers and native instructions

Python integers are arbitrary-precision values within available resources. In the pinned int implementation, compact cases and larger-digit arithmetic take different native paths. `increment(10**100)` can execute the same source-level expression with very different operand representation and native work from increment(7). User-defined types can implement addition slots and raise or return objects of other types. Counting the expression as one hardware ADD instruction would erase the behavior under investigation.

### A10 — Builtins and extensions cross an interface boundary

#### Calling native code

A Python-visible builtin implemented in C is represented by an appropriate callable object with native function information and calling-convention flags. Calling it dispatches into native implementation code using CPython's callable/vectorcall machinery as applicable. Its body is not necessarily a separate Python code object disassembled by dis. Asking dis to show Python bytecode for an arbitrary C builtin can therefore be the wrong inspection tool.

A native extension module is normally a shared library selected by an extension loader. Loading it involves dynamic linking and an initialization interface. The module can create Python objects and callable wrappers exposed to Python. Its C function must follow reference-ownership and error-reporting contracts: a successful object-returning function returns an appropriate owned reference; an error path returns NULL with a Python exception set. Violating those contracts can cause leaks, use-after-free behavior, a SystemError or a crash rather than a clean application exception.

The stable ABI and limited API are related but distinct compatibility concepts. A platform-specific wheel tag or extension suffix must fit the target runtime/platform, and external shared-library requirements can still fail after filename compatibility checks pass. A pure-Python package does not have the same native linkage surface.

#### GIL and thread-state boundaries

Native code may release the GIL around suitable blocking or computational work, but that is an implementation choice. It must obey the rules for accessing Python runtime state while detached/released. It is incorrect to infer that every C extension automatically releases the GIL or that native execution is always parallel. It is equally incorrect to treat the GIL as isolation from arbitrary unsafe native memory operations.

A useful experiment compares a small Python loop with a known native operation only after identifying what exactly is being measured. Wall time can include scheduling, I/O, cache state and interpreter overhead. The objective here is interface comprehension; no fabricated speedup claim is needed. The packaging module supplies a real native-extension build specimen separately, so build failures and import/load behavior can be investigated without completing the learner's course assignments.

#### Failure design

Distinguish compile error, link error, unsupported artifact, missing shared-library dependency, extension initialization failure, runtime Python exception and native memory corruption. Their observation tools differ. A wheel installation exit code cannot prove every native symbol will link on every deployment target, and an import smoke test cannot prove correct reference ownership under all input paths.

### A11 — Object headers, payloads and container references are concrete layouts

#### PyObject is a header contract, not the whole object

`Include/object.h` in v3.12.3 defines `struct _object` with reference-count representation and a type pointer. The exact header depends on configuration and architecture; optional debug/tracing features can add or alter bookkeeping. On a conventional 64-bit release build, pointer-sized reference-count/type fields explain a typical 16-byte base header, but the source definition and measured build must precede any fixed offset assertion.

The type pointer connects an object to its type definition and operation slots. A list's payload is not a source-code string such as `[1, 2]`. In the inspected `Include/cpython/listobject.h`, a list contains variable-object bookkeeping, an `ob_item` pointer to a separately allocated array of PyObject pointers and an allocated-capacity field. Logical length and capacity are different quantities. Growing a list can move/reallocate its item array while the list object identity stays stable.

A tuple stores references under a different layout and immutability contract. A Python int uses a type-specific arbitrary-precision representation; in 3.12 its internal long representation uses a tagged value structure rather than blindly repeating older ob_size-based diagrams. A dictionary's current compact representation is also more than a table of inline complete Python values. When teaching layouts, identify the exact type/version before drawing offsets.

| Assignment or mutation | Namespace/container change | Object identity consequence |
| --- | --- | --- |
| `b = a` | Bind b to a's current object | No copy of list payload |
| `b.append(7)` | Mutate referenced list and its item storage | a and b still refer to the same list |
| `b = []` | Rebind b to a new list | a still refers to the earlier list |
| `c = list(a)` | Allocate another outer list and copy element references | Outer identity differs; contained mutable objects can remain shared |
| `del a` | Remove one binding | Object survives if another owning reference remains |

The identity address reported by id in CPython can be reused after an object is destroyed. Therefore comparing id values across disjoint lifetimes is not evidence that one old object survived or that two simultaneously live objects share identity. Keep both objects alive when testing identity relationships.

#### A shallow-size example

```python
import sys

inner = bytearray(1_000_000)
outer = [inner]
copy = list(outer)
print(outer is copy, outer[0] is copy[0])
print(sys.getsizeof(outer), sys.getsizeof(inner))
```

The outer shallow size is small compared with the reachable bytearray storage. The copied outer list adds another container and a reference, not a second million-byte bytearray. A retained-size analysis must decide how shared reachable objects are counted. Simply summing shallow sizes along every path can double-count shared objects and loop on cycles.

### A12 — Reference ownership explains lifetime more precisely than variable counts

#### Strong, borrowed and transferred references

A strong/owned reference is an obligation to keep the object alive and eventually release the reference according to the API contract. A borrowed reference does not confer that independent ownership obligation; it is safe only while some appropriate owner/lifetime guarantee remains. Reference transfer means an API consumes ownership from the caller under a documented contract. These are C API lifetime rules, not different Python object classes.

The pinned interpreter-frame definition provides real examples: f_code is labeled a strong reference, while f_globals and f_builtins are labeled borrowed for applicable frame states. LOAD_FAST/LOAD_CONST in bytecodes.c explicitly increment references. Describing every pointer visible in a debugger as one independently counted owning reference would be incorrect.

`Py_INCREF` increments or otherwise handles ownership accounting under implementation rules. `Py_DECREF` releases a reference and can invoke the type deallocator when the count reaches zero. CPython 3.12 immortal-object handling means some frequently used objects do not behave like a simple finite counter increment/decrement diagram. Do not use None or a small cached int to teach exact mortal-object reference-count arithmetic without inspecting that special case.

```python
import sys

obj = object()
first = sys.getrefcount(obj)
alias = obj
second = sys.getrefcount(obj)
del alias
third = sys.getrefcount(obj)
print(first, second, third)
```

The measurement call itself passes a reference. Interpreters, optimizers, frames and other probes can introduce additional references. A controlled delta under the same measurement pattern is more defensible than an absolute universal count. This experiment is specific to CPython's exposed getrefcount behavior and must not be presented as a Python-language guarantee.

#### Deallocation can re-enter Python

Dropping a reference can run destruction/finalization behavior. A destructor or weak-reference callback can execute code that observes or mutates other state. This is why C implementation cleanup ordering and temporarily inconsistent containers matter. The reference decrement is not semantically always a side-effect-free arithmetic operation.

Resource management remains explicit even with prompt reference-count reclamation in common cases. A context manager establishes cleanup behavior at a defined control-flow boundary. Relying on the incidental time at which a reference count reaches zero can fail under cycles, retained traceback frames or alternative implementations. File descriptor lifetime should be verified by closure state or OS observation, not by hoping that an unreachable local is immediately reclaimed everywhere.

### A13 — Cyclic collection uses graph information beyond raw reference counts

#### A two-object cycle

Consider two user instances A and B with a.peer = B and b.peer = A. While local names a and b exist, the objects have references from outside the cycle and from each other. After deleting those two names, each can retain an incoming internal-cycle reference. Reference counting alone cannot infer that no program root can reach either object.

The cyclic collector tracks eligible objects and uses type traversal callbacks to discover references relevant to cycle analysis. Not all Python objects are tracked, and tracking can depend on content/optimization state. An integer does not need to be tracked merely because it is an object. `gc.is_tracked` is an observation for the particular value at that point, not a universal property inferred from its printed repr.

In pinned `Modules/gcmodule.c`, `deduce_unreachable` calls `update_refs`, `subtract_refs` and `move_unreachable`. Conceptually, the collector begins with reference accounting for the candidate set, subtracts references attributable to edges within that set and traces which candidate objects remain reachable from externally supported candidates. The implementation has important details, flags and restoration logic; this explanation is a bounded graph account of those source stages, not a replacement collector implementation.

| Stage | Information being used | Question answered |
| --- | --- | --- |
| Candidate preparation | Tracked containers in the collection set | Which objects participate in this pass? |
| Reference snapshot | Current accounting copied to GC work state | What incoming support is visible before internal-edge subtraction? |
| Internal-edge subtraction | Type traversal of candidate references | Which support came only from within the candidate graph? |
| Reachability separation | External support plus graph traversal | Which candidates can still be reached from outside? |
| Finalization/cleanup | Weakrefs, finalizers, resurrection checks and clear operations | Which still-unreachable cycles can be broken safely? |

`gc_collect_main` handles weak references, finalizes eligible garbage, checks for objects resurrected by finalizers and deletes/clears still-unreachable garbage. A finalizer can change reachability, so a pre-finalization unreachable determination is not necessarily the last word. That is why an implementation needs phases rather than just free every object whose temporary count became zero.

#### Controlled evidence with weak references

Create two weak-referenceable instances in a function, link their peer fields, return only weakrefs, disable automatic cyclic collection around that controlled creation, then inspect weakrefs before and after an explicit `gc.collect`. Restore the previous GC-enabled state in finally. The fixed probe avoids printing the strong objects or storing them in an inspection result, which would accidentally keep them alive.

The printed collection count can include unrelated garbage. The stronger assertion is that the two weakrefs were live before the explicit collection and dead afterwards under the controlled setup. A debug option such as SAVEALL changes retention behavior and must not be enabled silently. Objects with special finalization behavior deserve a separate experiment rather than being smuggled into the simplest cycle example.

### A14 — Pymalloc, native allocation and OS mappings have different granularities

#### Allocation domains and small-request machinery

The Python memory APIs distinguish allocation domains such as raw memory, Python memory and object memory. Their intended contracts and allocator choices matter, especially for extensions. Matching allocation and free families is required; allocating through one family and freeing through another is not a safe optimization.

The inspected obmalloc implementation uses a small-request threshold of 512 bytes for the relevant pymalloc path. A request is mapped to an alignment-based size class. Pools supply fixed-size blocks for one class, and arenas supply the larger regions from which pools are managed. Pool metadata tracks free blocks and links participating pools. Arena metadata tracks allocation and availability. The exact arena/pool sizes and alignment are build/platform parameters; read pycore_obmalloc.h and the actual statistics instead of copying one 32-bit diagram into a 64-bit build.

`pymalloc_alloc` checks whether a small allocation can be served from an existing used pool. If a pool has available blocks, userspace metadata can satisfy the request. If no suitable pool exists, allocation may obtain a pool from a usable arena or obtain a new arena. Large requests or failed small-path allocations can use underlying raw/native allocation paths. Arena allocation can in turn use OS mapping facilities through the configured arena allocator.

This chain explains why one Python object allocation often produces no mmap/brk syscall. It also explains why a Python object deallocation does not imply one page returns to the kernel. Other live blocks can keep a pool in use; live pools can keep an arena in use; the underlying native allocator can retain free space. A process's RSS can remain elevated after a large batch of Python objects becomes unreachable without every byte representing a live-object leak.

#### Diagnose retention with multiple observations

| Observation | Plausible mechanism | Next discriminating check |
| --- | --- | --- |
| Python traced bytes fall; RSS remains high | Allocator/cache retention or untraced native memory | Inspect allocator statistics, known native allocations and process maps |
| Traced bytes remain high after deleting a name | Other retaining references, traceback/frame retention, caches | Identify live graph roots and controlled reference paths |
| One list grows but its id stays constant | Item array reallocation while header identity survives | Inspect capacity/size changes through safe probes or matching C source |
| Many tiny allocations produce few syscalls | Existing pools/arenas satisfy requests | Compare allocator statistics before/after a controlled batch |
| Memory rises only with a native extension | Extension allocations or external library cache | Use extension-specific ownership/state investigation |

`sys._debugmallocstats`, when available in the relevant CPython build, writes allocator statistics to stderr. It is a diagnostic interface, not a stable application API. Keep the exact runtime/build and allocator environment variables in the evidence record. Debug allocator hooks add padding and checks, so their block sizes differ from an ordinary release allocator's layout even for the same logical Python objects.

Do not use ctypes to read an arbitrary id as a guessed structure merely to obtain a dramatic memory picture. A wrong layout or lifetime assumption can crash the process. Prefer pinned C definitions, a deliberately compiled type-aware extension, debugger inspection of a matching build where permitted, and ordinary Python-level observations. A21 does the debugger inspection: GDB reads `struct pool_header` from DWARF information in `python3.12d`, and strace ties each allocation phase to its `mmap` and `brk` calls.

### A15 — Use the source and experiments together to defend an explanation

#### A reproducible evidence sequence

1. Record the selected executable, sys.version, architecture, build flags/configuration and relevant allocator environment. Distinguish the source revision from the measured runtime.
2. Start with a fixed tiny specimen and one predicted state transition. Identify the owner of each relevant piece of state.
3. Capture the operation at the appropriate layer: tokenizer/AST/dis for compilation, source and frames for invocation, module state for imports, mappings/resource counters for VM, and native disassembly for CPU instructions.
4. Follow exact source symbols and inspect their callers/callees. Note optional branches rather than writing one universal fake call stack.
5. Change one input: operand type, name binding, source syntax, startup flag, retained reference or allocation pattern. Explain which phase should change and which should remain the same.
6. Record a boundary the experiment does not establish. A successful int operation does not prove every numeric type path; a mapping does not expose physical ownership; source inspection does not prove an invocation took a branch.

This is still supplementary study, not a mastery verdict. A learner demonstrating that a prepared script runs has shown a narrower result than independently explaining a new failure or modifying the mechanism under changed constraints. The app should support those investigations while leaving the course's independent assignments to the learner.

#### Delayed-transfer prompts

- A program imports a module once, then calls a function from it a million times. Which compilation, module-execution, function-frame and native-operation work can recur, and which normally does not?
- A Python frame remains reachable through a stored traceback. Why can deleting the buffer's original name fail to release its storage?
- A wheel installed correctly on one Linux host but fails to import a native extension on another. Which boundaries can fail before any Python function in that extension executes?
- After allocating and releasing many small objects, tracemalloc falls but RSS does not. What two observations would distinguish retained live objects from allocator retention?
- A fresh process with `-S` behaves differently inside a venv under 3.12 and 3.14. Which startup ownership change should be checked before diagnosing a corrupt environment?
- The disassembly after warm-up shows a specialized binary operation. What observation would establish guard failure or changed input behavior without claiming one opcode equals one native instruction?

No answers are auto-graded here. Use a controlled experiment, exact source and an explanation of the first incorrect assumption to assess the reasoning. The remaining environment limits—native tracing restrictions, unavailable debugger features or target-specific measurements—must remain explicit rather than being represented by invented output.

### A16 — Read the exact-baseline measurements, including what changed under observation

The expanded execution probe was run against an actual locally built **CPython 3.12.3** executable, configured with `--with-pydebug --without-ensurepip`, on Linux x86-64 with GCC 14.2.0. The complete record is `evidence/execution-deep.json`. Every subprocess retains its argv, cwd, stdout, stderr and exit status. Nineteen recorded commands completed with exit status zero. The runner's own interpreter is not evidence of the child interpreter version; the identity probe inside the selected executable establishes that separately.

#### Type-aware native layout observation

A tiny fixed extension was compiled against the configured exact-source headers. It uses `sizeof` and `offsetof` on known structures and returns integers through Python's C API. It does not dereference guessed addresses supplied by a user. Its output for this **particular debug build** was:

| Quantity | Observed bytes |
| --- | --- |
| `sizeof(PyObject)` | 16 |
| `sizeof(PyVarObject)` | 24 |
| `sizeof(PyListObject)` | 40 |
| `sizeof(PyGC_Head)` | 16 |
| `offsetof(PyObject, ob_type)` | 8 |
| `offsetof(PyListObject, ob_item)` | 24 |
| `offsetof(_PyInterpreterFrame, localsplus)` | 72 |
| `sizeof(_PyInterpreterFrame)` with its declared one-slot tail | 80 |
| Allocator alignment | 16 |
| Small-request threshold | 512 |
| Pool size | 16,384 |
| Arena size | 1,048,576 |

The frame's declared one-slot size is not the allocation size for every invocation. Code-dependent local/stack storage extends the relevant layout convention. `Py_DEBUG` was 1 while `Py_TRACE_REFS` was 0. That is a concrete example of why “debug build” must not be equated with every optional debug/tracing feature. Diagnostic allocator hooks add their own overhead; the header sizes above do not tell you every underlying allocation's total padded block size.

#### Ownership and GC observations

For one fresh mortal `object()`, the same `getrefcount` measurement pattern produced 2 before aliasing, 3 with a second binding and 2 after deleting that binding. Those absolute values describe this probe; the useful invariant is the +1/-1 delta with one controlled ownership change. None and cached small integers were deliberately excluded from that arithmetic because immortal/shared-object behavior would introduce a different mechanism.

Two weak-referenceable instances linked in a cycle remained live after their external owning names disappeared while automatic cyclic collection was disabled. After explicit collection both weakrefs were dead; the reported collection count was 2 in this run. The implementation claim is supported jointly by the weakref state transition and inspected GC source. It is not a promise that every future `gc.collect()` call returns 2.

#### Allocation and fault observations

The OS page size was 4096. Allocating a 16 MiB bytearray increased this process's minor-fault count from 3163 to 7260; touching one byte per page afterwards left it at 7260. This is useful precisely because it defeats a simplistic expectation that every first explicit loop touch must be the first access to each page. Construction/zeroing or the allocator path can already access the pages.

A separate traced-allocation batch of 20,000 64-byte bytearrays produced a live traced-byte observation of 2,593,728 and fell to 832 after deletion and collection under this probe. The traced peak remained above the final live value. These numbers are captured observations with interpreter/debug overhead, not a universal memory-cost formula for bytearray or a benchmark target.

The runtime printed small-block allocator statistics with a 512-byte threshold and 32 size classes. That matches the build's 16-byte alignment and source configuration, rather than the older-looking 8-byte-class summary comment elsewhere in the same header. Reading the active preprocessor branch and measuring the built artifact resolves that apparent conflict.

#### Execution and startup observations

The fixed audit/profile probe recorded a compile event, an exec event, Python call/return events for the module/function, and C call/return events for `len`. These are interpreter-provided observations, not a native stack trace. Two calls to inner used the same code identity while their local x values were 7 and 11. The function's code was shared; invocation state differed.

An exact-baseline venv created without pip showed a venv prefix during normal startup and the base `/usr/local` prefix under `-S`; site was present in sys.modules for the former and absent for the latter. This is a measured 3.12.3 instance of the startup distinction described earlier. The temporary directory was removed after the probe, so recorded paths are historical evidence rather than locations the application expects to remain importable.

### A17 — Decode the measured native instructions without confusing their addresses with Python state

The retained C specimen's `objdump` output provides a concrete x86-64 example. It was compiled with `-O0 -g`; optimizing or changing the compiler can alter the instruction sequence. The following instruction text is taken from `evidence/native.json`, not invented to fit a diagram:

```text
mov    $0x40,%edi
call   1060 <malloc@plt>
mov    %rax,-0x8(%rbp)
cmpq   $0x0,-0x8(%rbp)
jne    1194 <main+0x2b>
```

Under the x86-64 System V ABI used by that specimen, the first integer/pointer argument is passed in RDI and a pointer result is returned in RAX. Writing the 32-bit EDI register establishes the corresponding zero-extended value in RDI, so the first instruction prepares the argument 64 for malloc. The CALL transfers execution through the linked malloc entry and establishes a native return address. On return, the pointer result in RAX is stored into a stack slot addressed relative to RBP. The comparison and branch implement the C source's null-result check.

The CPU fetches and decodes these native instruction bytes. A modern implementation can translate instructions internally into execution operations, use caches and execute work under microarchitectural constraints. Those details are processor-specific and were not measured here. The architectural behavior—register and memory effects defined by the instruction set—is the level needed to follow this example without pretending to have a pipeline trace.

Later instructions in the same retained disassembly include:

```text
lea    -0xc(%rbp),%rdx
lea    0x2e80(%rip),%rdx
mov    %rax,%rsi
call   1050 <printf@plt>
```

These are selected lines from different points, not an uninterrupted four-instruction sequence. LEA computes an address expression; it does not read the object stored at that resulting address. The first expression obtains the address of a native stack local. The RIP-relative expression obtains the address of the static counter under the linked program's addressing scheme. Argument preparation for printf ultimately places the format pointer, PID value and three object addresses in the ABI's argument registers. The intervening moves matter; inspect the complete recorded sequence before reconstructing all argument values.

#### Four different things called a stack

| State | Owner/representation | What a push or call changes |
| --- | --- | --- |
| Native thread stack | Memory mapping plus RSP and ABI conventions | Native return addresses, saved registers, locals as generated by compiler |
| Python interpreter frame chain | `_PyInterpreterFrame.previous` and thread execution state | Python call/return linkage and execution metadata |
| Python operand stack | Slots within interpreter-frame storage | References consumed/produced by Python instructions |
| Traceback chain | Python traceback objects referring to frames | Recorded exception propagation context |

A native CALL can enter a C function that executes many Python operations, or a Python call can enter a new interpreter frame using a path that avoids another recursive C evaluator call. The identical word does not establish identical storage or one-to-one growth.

#### Addresses in a disassembler have a context

An address shown as `1169 <main>` in this linked artifact's disassembly is part of that artifact's virtual-address/link layout. A position-independent executable can be relocated at runtime. It must not be compared directly with a runtime pointer printed under ASLR as though both were unconditionally absolute physical addresses. File offsets, linked virtual addresses, runtime virtual addresses and physical addresses are separate coordinates.

Instruction caches and data caches contain bytes; the TLB caches address translations and associated access information. A successful cache hit does not mean no virtual-address translation rules exist. Conversely, a TLB miss is not automatically an invalid access or major page fault; the processor can obtain a translation from page-table state under the architecture's rules. This is why a Python object access cannot be assigned one universal number of RAM accesses from the source expression alone.

The experiment establishes that this compiler/linker emitted the recorded bytes for a known C program and that its executable ran. It does not establish which CPU cache line was resident, the number of retired micro-operations, native instruction timings or the exact CPU sequence for every CPython opcode. Those would require separately designed measurements and declared hardware conditions.

### A18 — The release interpreter on the learner's distribution: ELF, ld.so and startup system calls

Sections A16 and A17 measured a locally built `--with-pydebug` 3.12.3. The records in `evidence/native-trace.json` measure the executable a learner on Ubuntu or Linux Mint actually runs: `/usr/bin/python3.12` from `python3.12-minimal 3.12.3-1ubuntu0.18` (GNU build ID `2977cf0b…`), plus `python3.12d` from `python3.12-dbg` of the same source package for the debugger records. Label: **Measured execution (ASSISTANT_RUN)**, captured 11 December 2026 with strace 6.8 and GDB 15.1 on Linux 6.18 x86-64. Every command ran with only `PATH`, `LANG` and a temporary `HOME`; temporary paths are recorded as `$WORK`. Regenerate with `python3 experiments/native_trace.py` on a machine that has strace, GDB and `python3.12-dbg`.

Hardware and kernel refresher. Program headers, mappings, demand paging and `/proc/self/maps` are taught in the Memory Systems Lab (III.03 *A process's address space*, III.15 *Demand paging and the zero page*, III.16 *File mappings, the page cache and major faults*); this section only adds what is specific to the CPython binary.

#### What the release binary is made of

`readelf` on the release binary reports type `EXEC` (not PIE), entry `0x657c50`, PT_INTERP `/lib64/ld-linux-x86-64.so.2` and four PT_LOAD segments: R at `0x400000`, R+X at `0x420000` (≈2.9 MiB of code), R at `0x704000`, and RW at `0xa29dc8` whose memory size exceeds its file size by 0x3808 bytes of zero-initialised `.bss`. DT_NEEDED lists only `libm`, `libz`, `libexpat` and `libc`. Although `sysconfig` reports `Py_ENABLE_SHARED=1` and `LDLIBRARY=libpython3.12.so` (the distribution also ships a shared library for embedders), this executable links the interpreter statically and does not load `libpython3.12.so`. The `LD_DEBUG=libs` record shows ld.so searching for the four libraries in DT_NEEDED order and running initialisers after relocation, libc's immediately after ld.so's own.

The binary is stripped. Its dynamic symbol table holds 1,765 exported names: `_PyEval_EvalFrameDefault`, `PyObject_Malloc` and `Py_BytesMain` are present; static functions such as `new_arena`, `builtin_len`, `cfunction_vectorcall_O` and `pymain_run_python` are absent and exist only in the debug build's symbol table. That absence decides what a native tool can name (A20).

#### Startup system calls

Question: what does `python3.12 -I -c pass` ask of the kernel, and which of those requests are caused by file-based modules? Isolated variables: `-X frozen_modules=off` and `-S`, one at a time.

| Variant | System calls | `.pyc` files opened |
| --- | --- | --- |
| default | 395 | 6: `encodings/__init__`, `encodings.aliases`, `encodings.utf_8`, `sitecustomize`, `_distutils_hack/__init__`, `tarfile_data_filter_default` |
| `-X frozen_modules=off` | 604 | 15: adds `_collections_abc`, `_sitebuiltins`, `abc`, `codecs`, `genericpath`, `io`, `os`, `posixpath`, `site`, `stat` |
| `-S` | 277 | 3: the `encodings` modules only |

Competing predictions: every startup module is read from the standard library directory, or some are compiled into the executable. Result: ten modules that the default run imports produce no file access at all; they are frozen into the executable and become file accesses only when freezing is turned off. `-S` removes `site`, which removes `sitecustomize` and the two modules that `.pth` files start (below). In all three runs the order is the same: `execve` (call 0), ld.so reads `/etc/ld.so.cache` (4), opens libc (32), the first 1 MiB anonymous `mmap` (77), `getpath` probing for `pyvenv.cfg` (83), and the first `.pyc` (123). The 1 MiB mapping before any Python module is imported is a pymalloc arena: record `arena-origin-strace-k` shows its stack as `__mmap ← PyMem_RawCalloc+0x80 ← PyObject_Malloc+… ← _PyObject_GC_New ← PyDict_New ← … ← Py_InitializeFromConfig`. The binary is stripped, so the two inner names are only the nearest exported symbols in front of static code (A20 explains the labelling); in the source the static path is `_PyMem_ArenaAlloc` called from `new_arena`. The exported caller chain shows that `PyDict_New` during interpreter initialisation needed the first object block (A21). Limits: counts depend on this filesystem, distribution layout and environment; strace stops the process at each call, so no durations are recorded.

#### Correction (11 December 2026): which startup modules belong to the distribution

The first version of this table listed five `.pyc` files and called `tarfile_data_filter_default` a distribution hook. Both statements were wrong. The capture script collected `.pyc` names by base name, so `encodings/__pycache__/__init__.cpython-312.pyc` and `_distutils_hack/__pycache__/__init__.cpython-312.pyc` collapsed into one entry; the full paths in record `pyc-check-mode-default` show six files, and record `startup-syscalls-repeat` in `evidence/native-trials.json` counts six in each of 7 runs. The two files outside `/usr/lib/python3.12` are started by `.pth` files that `site` executes, and neither is part of `python3.12-minimal`:

| `.pyc` | Started by | Owner (`dpkg -S`) |
| --- | --- | --- |
| `_distutils_hack/__init__` | `/usr/lib/python3/dist-packages/distutils-precedence.pth` | `python3-setuptools` |
| `tarfile_data_filter_default` | `/usr/local/lib/python3.12/dist-packages/tarfile_data_filter_default.pth` | no package; a file of the capture machine's image |

`sitecustomize` is distribution-owned: `/usr/lib/python3.12/sitecustomize.py` belongs to `libpython3.12-minimal` and is a symbolic link to `/etc/python3.12/sitecustomize.py`. Consequence for the learner: on Linux Mint the default count and the `.pyc` list depend on which packages put `.pth` files in `dist-packages`. Without `python3-setuptools` and without the image-specific file, the source predicts four `.pyc` files (the three `encodings` modules and `sitecustomize`) and fewer system calls; this was not measured on Mint (**Unverified**). The `-X frozen_modules=off` and `-S` comparisons, the order of the milestones and the arena origin do not depend on those files. Repetition (`startup-syscalls-repeat`, 7 runs each, same machine): default 395 every run, `-X frozen_modules=off` 604 every run, `-S` 277 or 278. `experiments/native_trace.py` now records full paths.

### A19 — Import system calls and the two kinds of `.pyc` validation

#### A package import, cold and warm

Question: which file-system operations does `import labpkg.mod` perform, and what changes between a first import, a second import, an import after the source's mtime changes, and an import under `-B`? The tree is created fresh in a temporary directory; only calls naming that tree are kept.

| Run | Calls on the tree | Source read | `.pyc` written |
| --- | --- | --- | --- |
| cold | 29 | yes | yes: `mkdir __pycache__`, write to `*.pyc.<id>`, two `rename`s |
| warm | 17 | no | no |
| source mtime +10 s | 22 | yes | `mod` only, one `rename` |
| cold with `-B` | 19 | yes | no |

`FileFinder` lists each directory once (`getdents64`) and answers later lookups from that cached listing, so no `stat` is spent on absent files such as `mod.cpython-312-x86_64-linux-gnu.so`. Package detection is different: it stats `__init__` with each extension-module suffix (`.cpython-312-x86_64-linux-gnu.so`, `.abi3.so`, `.so`) and receives ENOENT before it finds `__init__.py`, in every run. A new `.pyc` is written under a temporary name and renamed over the final name, so a concurrent reader never sees a partly written file. Source: `Lib/importlib/_bootstrap_external.py` in `sources/cpython-3.12.3` (`_write_atomic`, `FileFinder._fill_cache`, `SourceLoader.get_code`).

#### Why startup reads `encodings/__init__.py` after a valid `.pyc`

The default startup trace opens `encodings/__pycache__/__init__.cpython-312.pyc`, reads 5,790 bytes, and then opens and reads `encodings/__init__.py`. The warm user import above never reads its source. The headers explain the difference: all four distribution-compiled modules checked in record `pyc-header-flags` have flags = 3, meaning a hash-based `.pyc` (bit 0) whose source must be checked (bit 1). The 8 bytes after the flags equal `importlib.util.source_hash()` of the installed source. For such a file `SourceLoader.get_code` reads the source and compares SipHash values on every import; a timestamp-based `.pyc` such as the one written for `labpkg` compares mtime and size from `stat` and does not open the source. Isolated variable: `--check-hash-based-pycs never`. Result: the same startup opens the same six `.pyc` files and no `.py` file. Interpretation: the extra source reads are the cost of reproducible, hash-validated distribution bytecode, not a stale cache. Limit: python.org and self-built installations normally use timestamp `.pyc` files and do not show this.

### A20 — Python frames and C frames, measured with GDB and strace -k

Refresher: native call frames, return addresses and the x86-64 calling convention are covered in the Memory Systems Lab (II.02 *From C to machine code*) and in A17 above. This section measures how CPython 3.12 maps Python calls onto them.

#### The experiment

Question: when `len()` runs inside `measure()`, how many native `_PyEval_EvalFrameDefault` invocations hold the Python chain `measure → outer → <module>`? Isolated variable: whether `measure` is called from bytecode (`return measure()`) or by a C function (`sorted([[1, 2, 3]], key=measure)`). Competing predictions: one evaluator per Python call (the pre-3.11 recursive model), or one evaluator per entry from C. GDB runs `python3.12d` with a breakpoint on `builtin_len`, prints `bt`, `py-bt` and fields of the `_PyInterpreterFrame` named `frame` in the innermost evaluator.

| Case | Python frames (`py-bt`) | `_PyEval_EvalFrameDefault` in `bt` | Frame chain from the innermost evaluator (`owner`) |
| --- | --- | --- | --- |
| called from bytecode | measure, outer, `<module>` | 1 | measure (0) → outer (0) → `<module>` (0) |
| called by `sorted` | measure, outer, `<module>` | 2 | measure (0) → `<interpreter trampoline>` (3) → outer (0) |

In the first case one C invocation of the evaluator runs all three Python frames: `CALL` pushes a new `_PyInterpreterFrame` and jumps back to the dispatch loop. In the second, the native stack between the two evaluators is `PyObject_CallOneArg → list_sort_impl → list_sort → builtin_sorted`; `_PyEval_Vector` entered a fresh evaluator and pushed an entry frame whose `co_name` is `<interpreter trampoline>` and whose `owner` is 3, `FRAME_OWNED_BY_CSTACK` in `Include/internal/pycore_frame.h`. When that evaluator returns through the entry frame, control goes back to C instead of continuing with the caller's bytecode. `frame` lies inside `tstate->datastack_chunk … datastack_limit` (the test printed 1) and is far from `$sp`: interpreter frames are allocated in a per-thread data stack, not on the C stack.

The same contrast on the **release** binary, using `strace -k` at a `getppid()` call made inside `measure`, shows one `_PyEval_EvalFrameDefault` return address for the bytecode call and two for the `sorted` callback. Because the release binary is stripped, strace labels static functions with the nearest preceding exported symbol: `os_getppid` appears as `_Py_AtExit+offset` and `cfunction_vectorcall_*` as `PyCMethod_New+offset`. Only exported names such as `_PyEval_EvalFrameDefault` and `PyList_Sort` are reliable in that output. Limits: `python3.12d` is compiled with `-Og` and `Py_DEBUG`, so inlining differs from the release build; the frame-count result was reproduced on the release binary only through exported symbols.

Consequences. Python recursion depth and C stack depth are separate quantities in 3.12: deep pure-Python recursion grows the data stack, while recursion that passes through C (key functions, `__eq__` called by a C container, extension callbacks) also consumes C stack for every crossing. A native profiler or core dump without CPython-aware unwinding shows only the evaluator entries, not each Python function.

### A21 — From `bytes(100)` to an `mmap`: pymalloc, glibc and the kernel

Refresher: what an anonymous mapping, a page fault and RSS are, and how glibc chooses between `brk` and `mmap` (`M_MMAP_THRESHOLD`), is covered in the Memory Systems Lab (III.03, III.15, III.19 *What a page fault costs*). This section measures the CPython layer above it.

#### Configuration read from the source

`Include/internal/pycore_obmalloc.h` at v3.12.3 on 64-bit Linux selects `ALIGNMENT` 16, `SMALL_REQUEST_THRESHOLD` 512, `POOL_SIZE` 16 KiB and `ARENA_SIZE` 1 MiB (large pools and arenas are enabled together with the radix tree). A request of *n* ≤ 512 bytes uses size class `(n-1) >> 4`, block size `(class+1) × 16`. Pools are found from a block address by `POOL_ADDR`, which rounds down to 16 KiB. Arenas come from `_PyMem_ArenaAlloc` in `Objects/obmalloc.c`, which calls `mmap(NULL, size, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANONYMOUS)`. Requests over 512 bytes, or when pymalloc cannot serve them, go to `PyMem_RawMalloc`, which is glibc `malloc`.

#### The experiment

A script allocates, in phases separated by `os.getppid()` markers that appear in the strace output: 30,000 × `bytes(100)` (`sys.getsizeof` 133), 200 × `bytes(1000)` (1,033), one 4 MiB `bytes` (4,194,337), then reads `/proc/self/maps`, deletes the small objects and runs `gc.collect()`. It records each object's `id()` (its address in CPython) and the mapping that contains it. Isolated variable: the allocator, by `PYTHONMALLOC=malloc` on the release binary, and by using the debug build whose default allocator wraps pymalloc with debug hooks. These runs use `-s -P` instead of `-I`, because `-I` implies `-E` and would ignore `PYTHONMALLOC`.

| | Release (pymalloc) | Release, `PYTHONMALLOC=malloc` | Debug build (hooks + pymalloc) |
| --- | --- | --- | --- |
| Syscalls in the 30,000-object phase | 4 × `mmap(1 MiB)` (4–5 over 7 runs), 1 other | 29 × `brk`, 1 `mmap` | 5 × `mmap(1 MiB)`, 3 `brk`, 1 other |
| Small objects in | anonymous 1 MiB arenas (30,000/30,000) | `[heap]` | anonymous arenas |
| Most common address step | 144 | 144 | 160 |
| Most small objects in one 16 KiB-aligned window | 113 | 114 (no pools) | 102 |
| 1,033-byte objects in | `[heap]` | `[heap]` | `[heap]` |
| 4 MiB object | own `mmap(4,198,400)`, object at mapping +16 | same, +16 | same, +48 |
| Arena `munmap(1 MiB)` after delete + collect | 2 (2–4 over 7 runs) | 0 | 3 |

Interpretation, checked against the source arithmetic:

- 133 bytes → class 8 → 144-byte blocks; (16,384 − 48-byte pool header) // 144 = 113 blocks per pool, the measured maximum. GDB on `python3.12d` with `PYTHONMALLOC=pymalloc` reads the real `struct pool_header` for one such object: `sizeof` 48, `szidx` 8, `maxnextoffset` 16,240 = 16,384 − 144, `arenaindex` 0, two arenas currently allocated.
- The debug hooks add `3 × sizeof(size_t)` = 24 bytes (`PYMEM_DEBUG_EXTRA_BYTES`), so 157 bytes → class 9 → 160-byte blocks and 102 per pool; GDB on the default debug allocator reads `szidx` 9.
- Without pymalloc the same objects come from glibc's `brk` heap. The 144-byte step there is glibc's chunk size for a 133-byte request (request + 8-byte header, rounded to 16), not a pymalloc class; the 16 KiB window count has no meaning without pools.
- 1,033 bytes exceeds 512 and goes to glibc in every configuration. The 4 MiB request exceeds glibc's mmap threshold and gets its own mapping of 4 MiB + one page; the object starts 16 bytes in (glibc's mmapped-chunk header). In the debug build it starts 48 bytes in: the object-domain debug hook adds 16 bytes before the data, and `_PyObject_Malloc`'s fallback calls `PyMem_RawMalloc`, whose raw-domain debug hook adds another 16 (source: `_PyObject_Malloc` and `_PyMem_DebugRawAlloc`, `data = p + 2*SST`).
- Freeing 30,000 objects returned only two whole arenas to the kernel in the release run (three in the debug run). Over 7 repeated release runs (record `allocator-repeat` in `evidence/native-trials.json`) the phase mapped 4 or 5 arenas and released 2 to 4, while the 144-byte step and the 113-per-window maximum were identical in every run. An arena is unmapped only when every pool in it is empty; the arena mapped at startup and arenas holding other live objects stay. The arena counts therefore depend on what startup left in partly used arenas; the block size and blocks per pool follow from the size-class arithmetic and do not vary.

Limits: `id()` equal to the address is a CPython implementation detail; arena counts vary by one between runs depending on what startup left in partly used arenas; region names are a single read of `/proc/self/maps`; glibc's threshold is dynamic after frees. Debug-build layouts differ from release layouts, which is why the release run is the reference for sizes.

### A22 — The GIL as two threads and a futex: measured hand-offs

Refresher: atomic instructions, fences and why a contended lock ends in a kernel sleep are covered in the Memory Systems Lab (V.04 *Fences and atomic instructions*, V.06 *Coherence: one value per address*, V.09 *False sharing*). This section adds only the CPython layer: which state is the GIL, which lines of `Python/ceval_gil.c` block and wake, and what the kernel sees.

Evidence used here, by kind:

| Kind | Where |
| --- | --- |
| Source-code inspection | `sources/cpython-3.12.3/Python/ceval_gil.c`, `condvar.h`, `thread_pthread.h`, `ceval_macros.h`, `Include/internal/pycore_gil.h`; walk **gil-handoff** in the Execution walks view (13 steps, each pinned to a line and a SHA-256) |
| Distribution check | `sources/ubuntu-python3.12-3.12.3-1ubuntu0.18/patch-impact.json`, produced by `research/ubuntu_patch_audit.py` |
| Measured execution, first capture | `evidence/native-trace.json`, records `gil-handoff-*` and `gdb-gil-state` (one run each) |
| Measured execution, repeated | `evidence/native-trials.json`, records `gil-timing-trials` (15 runs per configuration), `gil-release-futex-trials`, `gil-futex-attribution-*`, `gil-switch-number-trials` (7 runs each), `gil-futex-parser-check` |

#### Is the Ubuntu build's GIL code the upstream code?

`research/ubuntu_patch_audit.py` unpacks the `python3.12 3.12.3-1ubuntu0.18` source package, checks that its original tarball has the SHA-256 of python.org's `Python-3.12.3.tar.xz` (it does), applies all 89 patches in `debian/patches/series` (all apply) and compares every file. 117 files change. None of `ceval_gil.c`, `condvar.h`, `thread_pthread.h`, `ceval.c`, `ceval_macros.h`, `bytecodes.c` or `pycore_gil.h` is among them, so upstream line numbers are the Ubuntu build's line numbers. The debug binary agrees: GDB's `info line take_gil` and `info line drop_gil` (record `gdb-gil-state`) report lines 338 and 274 of `../Python/ceval_gil.c`, the first body lines of both functions in the retained upstream file. The files Ubuntu does change and this lab cites are listed in Part D (`site.py`, `sysconfig.py`, `venv`, `ensurepip`, `importlib/_bootstrap_external.py`).

#### State and the hand-off protocol, from the source

`struct _gil_runtime_state` (`pycore_gil.h:23`) holds `interval` in microseconds (default 5000, `_gil_initialize`, `ceval_gil.c:221`), `last_holder`, `locked`, `switch_number`, the pair `mutex`/`cond`, and, because `FORCE_SWITCHING` is defined, the pair `switch_mutex`/`switch_cond`. GDB on `python3.12d` after `sys.setswitchinterval(0.0005)` reads `interval` = 500.

1. A thread that wants the GIL calls `take_gil`, locks `gil->mutex` (`:364`) and, while `locked` is set, waits on `gil->cond` for at most one interval (`COND_TIMED_WAIT`, `:376` → `PyCOND_TIMEDWAIT`, `condvar.h:73` → `pthread_cond_timedwait`). The condition variable was initialised with `CLOCK_MONOTONIC` (`thread_pthread.h:136`).
2. If the wait timed out, the GIL is still locked and `switch_number` has not changed since the wait began, the waiter sets `gil_drop_request` and the eval breaker (`SET_GIL_DROP_REQUEST`, `:84`) and waits again. It does not take the GIL by force.
3. The holder keeps executing bytecode. At instructions that check the eval breaker (`JUMP_BACKWARD`, `bytecodes.c:2153`, via `CHECK_EVAL_BREAKER`, `ceval_macros.h:119`; also `RESUME` and calls) it enters `_Py_HandlePending`, which calls `drop_gil` and then `take_gil` (`ceval_gil.c:1054`, `:1058`).
4. `drop_gil` locks `gil->mutex` (`:297`), clears `locked`, signals `gil->cond` (`:300`) and unlocks (`:301`). Because a drop was requested and this thread is still `last_holder`, it then waits on `switch_cond` (`:323`) until another thread has taken the GIL. Without this step the dropping thread could re-take the GIL before the woken thread runs.
5. The woken waiter leaves the loop, sets `locked`, and, if it differs from `last_holder`, increments `switch_number` (`:416`), signals `switch_cond` (`:420`) and unlocks `switch_mutex` (`:421`) and finally `gil->mutex` (`:455`).

Mutual exclusion is established here, by the source: `locked` becomes 1 only inside `take_gil` while `gil->mutex` is held and after the loop has seen it 0. The measurements below do not prove it; they are consistent with it.

#### Which line made each futex call (debug build, `strace -k`)

`python3.12d` has symbols, so `strace -f -k -e trace=futex,getppid` prints the native stack of every futex call. `experiments/native_trials.py` resolves the interpreter frames with `addr2line` (executable loaded at `0x400000`, return address − 1) and keeps the first CPython frame above libc. libc's own internal labels are not used; the exported `pthread_*` function next to the CPython frame is. Two threads, 2,000,000 iterations, futex calls between the two `getppid()` markers:

| CPython line | libc call | Futex operation → result | 5 ms | 0.5 ms |
| --- | --- | --- | --- | --- |
| `take_gil :376` timed wait | `pthread_cond_timedwait` | `WAIT_BITSET` → `ETIMEDOUT` | 69 | 188 |
| `take_gil :376` | `pthread_cond_timedwait` | `WAKE` | 65 | 178 |
| `take_gil :376` | `pthread_cond_timedwait` | `WAIT` (re-locking the mutex) → ok / `EAGAIN` | 22 / 22 | 79 / 70 |
| `drop_gil :300` signal `cond` | `pthread_cond_signal` | `WAKE` | 63 | 172 |
| `take_gil :455` unlock `mutex` | `pthread_mutex_unlock` | `WAKE` | 64 | 173 |
| `drop_gil :301` unlock `mutex` | `pthread_mutex_unlock` | `WAKE` | 47 | 152 |
| `drop_gil :297` lock `mutex` | `pthread_mutex_lock` | `WAIT` → `EAGAIN` | 24 | 86 |
| `drop_gil :323` wait `switch_cond` | `pthread_cond_wait` | `WAIT_BITSET\|CLOCK_REALTIME` or `WAIT`, ok / `EAGAIN` | 61 | 163 |
| `take_gil :420` signal `switch_cond` | `pthread_cond_signal` | `WAKE` | 39 | 108 |
| `drop_gil :325`, `take_gil :421` unlock `switch_mutex` | `pthread_mutex_unlock` | `WAKE` | 39 + 22 | 108 + 55 |
| all of `ceval_gil.c` | | | **549 of 557** | **1,568 of 1,576** |

The other 8 calls in each run come from `thread_pthread.h:490` and `:553`, the lock that `Thread.join()` waits on. Grouping the calls by futex address gives six GIL words: one shared by `:297`, `:301`, `:376` and `:455` (`gil->mutex`), one by `:323`, `:325` and `:421` (`switch_mutex`), and two each for `:376`/`:300` and `:323`/`:420`. The two words per condition variable are consistent with glibc 2.39's condition variable, which keeps two waiter groups with a futex word each; that is read from glibc's design, not from retained glibc source (**Unverified** here).

What the table connects. Every `ETIMEDOUT` is step 1 ending without a signal, which is the precondition for a drop request in step 2. Every `drop_gil :300` wake is step 4 waking the waiter. Every `:323` wait is the holder blocking until the hand-off completes, and every `:420` wake is the new holder releasing it. `EAGAIN` means the futex word had already changed before the kernel put the thread to sleep, so the call returned at once; it is a lost race, not an error. An untimed `pthread_cond_wait` appears with `FUTEX_CLOCK_REALTIME` set and no timeout; with no timeout the clock flag has no effect. Limits: tracing stops the process at every futex call, which makes the debug runs slow (CPU/wall 0.36 at 5 ms) and changes how many hand-offs happen, so these counts are for attributing calls to lines, not for estimating hand-off frequency.

#### How often ownership changes, without tracing in between (GDB, `switch_number`)

GDB breaks only at the two `getppid()` markers and prints `gil->switch_number`. Seven runs per configuration, debug build, 2,000,000 iterations:

| Configuration | Ownership changes (median, min–max) | Wall s (median) | Wall time ÷ interval |
| --- | --- | --- | --- |
| 1 thread | 4 (4–4) | 0.459 | 92 |
| 2 threads, 5 ms | 94 (89–99) | 0.483 | 97 |
| 2 threads, 0.5 ms | 768 (749–787) | 0.521 | 1,041 |

With one worker thread the 4 changes are the main thread and the worker passing the GIL at thread start and `join()`. With two workers at 5 ms the number of ownership changes is close to the number of 5 ms intervals in the run, which is what steps 1–5 predict: each interval the waiter times out, requests a drop and receives the GIL. At 0.5 ms there were 0.74 changes per interval: a hand-off takes long enough that one cannot complete every 0.5 ms on this machine. These data do not say which part of the hand-off (wake-up latency, scheduling, the holder reaching an eval-breaker check) takes the time. `switch_number` counts only changes of holder; a thread that drops and re-takes the GIL itself does not increment it (`:414–416`).

#### Timing, repeated (release build, untraced)

Fifteen runs per configuration, 20,000,000 iterations in total in every configuration, configurations shuffled within each round with a fixed seed so that drift on the shared machine affects all of them. Host: 4 virtual CPUs (Intel Xeon 2.10 GHz), Linux 6.18, glibc 2.39, load average 0.08–0.25.

| Configuration | Wall s median (p25–p75; min–max) | CPU ÷ wall median | Voluntary context switches median |
| --- | --- | --- | --- |
| 1 thread | 0.509 (0.492–0.523; 0.457–0.641) | 0.98 | 6 |
| 2 threads, 5 ms | 0.587 (0.556–0.648; 0.530–0.722) | 0.98 | 292 |
| 2 threads, 0.5 ms | 0.599 (0.566–0.643; 0.518–0.755) | 1.01 | 2,030 |
| 4 threads, 5 ms | 0.599 (0.566–0.611; 0.544–0.651) | 0.98 | 581 |

Competing predictions: two threads halve the wall time, or they take turns. Result: no configuration was faster than one thread; every multi-thread median was 15–18 % slower, but every multi-thread range overlaps the one-thread range, so these data show "no speed-up" and do not establish the size of a slowdown. The 0.5 ms interval multiplied voluntary context switches by about 7 relative to 5 ms and changed the median wall time by 2 %, inside overlapping ranges. CPU ÷ wall near 1 means that on average about one CPU was busy for the process. That is consistent with the source's mutual exclusion but does not by itself show that two threads never ran at the same instant; the waiting thread's time is spent blocked in the kernel, not on a CPU.

#### Release-build futex counts, repeated, and a correction

Seven traced runs of the release binary (`strace -f -e trace=futex,getppid`, 20,000,000 iterations): 2 threads at 5 ms made 888 futex calls (median; 861–958) of which 110 were timed waits that returned `ETIMEDOUT`; at 0.5 ms, 6,704 (6,331–7,762) with 815 timeouts. The operations and results have the same pattern as the attributed debug runs; without symbols the release calls are not attributed to lines.

The first capture (`gil-handoff-*` in `native-trace.json`, table below) reported 105 and 775. Those totals are wrong. Under `strace -f`, a futex call that blocks while the other thread makes a call is printed as `<unfinished ...>` and completed later by a `<... futex resumed>` line; the first script parsed complete lines only and dropped every such call. Record `gil-futex-parser-check` reads one new trace both ways: 114 futex calls counted from complete lines only, 849 with the split lines joined (735 of 850 futex lines were split). `experiments/native_trace.py` now joins the lines. The first capture's timings and context-switch counts are not affected and are kept as captured:

| First capture (one run each) | Wall s | CPU s / wall s | Voluntary context switches | Futex calls as first reported (undercounted) |
| --- | --- | --- | --- | --- |
| 1 thread | 0.385 | 0.99 | 8 | 7 |
| 2 threads, 5 ms | 0.537 | 0.97 | 262 | 105 |
| 2 threads, 0.5 ms | 0.590 | 1.00 | 2,094 | 775 |

Two statements in the first version of this section are withdrawn: "two threads took 39 % longer than one" (one run; the repeated median ratio is 1.15 with overlapping ranges) and "at most one CPU executed bytecode at any moment" as a conclusion from CPU ÷ wall (the exclusion comes from the source, above).

#### What is specific to this machine

- Wall times, ratios and the 0.74 changes per 0.5 ms interval belong to a 4-vCPU shared virtual machine. On a learner's laptop the medians will differ; the absence of a speed-up and the shape of the futex pattern should not.
- Futex operation names depend on glibc's condition-variable and mutex implementation (2.39 here, as in Ubuntu 24.04 and Linux Mint 22) and on the clock chosen in `thread_pthread.h`.
- `strace` and GDB need ptrace permission. Ubuntu's `procps` package sets `kernel.yama.ptrace_scope = 1` in `/etc/sysctl.d/10-ptrace.conf`, which still allows a tool to trace a child it starts itself; every command here runs that way. The capture machine's kernel has no Yama module (`/proc/sys/kernel/yama/ptrace_scope` is absent), so attaching to an already running process may behave differently on Mint.
- This is the default GIL build. The free-threaded build of 3.13 and later replaces this mechanism and is outside this module. Code that releases the GIL (blocking I/O, `time.sleep`, many C extensions) is not covered by this measurement.

Reproduce: `sudo apt install python3.12-dbg strace gdb binutils`, then `python3 experiments/native_trials.py --out /tmp/native-trials.json` (about 75 s on the capture machine). Probes whose tool is missing are recorded as skipped with the reason. `python3 -m unittest tests.test_native_live` runs a short version and checks the invariants above on your machine.

### A23 — The shell's PATH lookup, one process's map and CPython's own machine code, measured

These three probes come from `experiments/gap_probes.py` (records `shell-exec`, `process-maps` and `disassemble-number-add` in `evidence/gap-probes.json`; Measured execution, ASSISTANT_RUN on Ubuntu `/usr/bin/python3.12`). They measure what A01, A04 and A17 otherwise explain from source or show for the lab's own C program.

**PATH lookup, fork and exec.** `strace -f -e trace=execve,clone,clone3,vfork,newfstatat bash -c 'python3.12 script.py; true'` ran with `PATH=/nonexistent:/usr/bin:/bin`. In the recorded order, bash (one PID) calls `newfstatat("/nonexistent/python3.12")`, which fails with `ENOENT`, then finds `/usr/bin/python3.12`, then calls `clone(... SIGCHLD)`. The new PID, not bash's, calls `execve("/usr/bin/python3.12", ["python3.12", "script.py"], ...)`. The trailing `; true` keeps bash from replacing itself with Python, which bash does for a lone last command; without it there would be no `clone`. After `execve`, the child's own path calculation repeats the PATH walk, then looks for its landmark `os.py` under `/usr/bin/lib/python3.12` (absent) before `/usr/lib/python3.12`: this is `getpath` deriving the prefix from the executable's directory (A05).

**One process's mappings.** The probe reads `/proc/self/maps` (60 mappings in the recorded run) and places five addresses:

| Address | Mapping | Permissions |
| --- | --- | --- |
| `id()` of a new small object | anonymous | `rw-p` |
| buffer of an 8 MiB `bytearray` | its own anonymous mapping of 8196 KiB | `rw-p` |
| `PyNumber_Add`, through `ctypes.pythonapi` | `/usr/bin/python3.12` | `r-xp` |
| libc `printf` | `/usr/lib/x86_64-linux-gnu/libc.so.6` | `r-xp` |
| start of the main stack, field 28 of `/proc/self/stat` | `[stack]` | `rw-p` |

The interpreter's own code is inside the executable's file mapping, not in a shared `libpython`: Ubuntu's `python3.12` links the interpreter statically (A18). The 8 MiB buffer sits in an anonymous mapping 4 KiB larger than itself, the shape glibc gives an allocation it serves with `mmap`; A21 traces that path call by call. Addresses change with each run (ASLR); the region names and permissions are the observation.

**CPython's machine code.** `gdb -batch -ex 'disassemble /r PyNumber_Add' /usr/bin/python3.12` disassembles the release binary from its dynamic symbol table, without debug information: 161 instructions at `0x53bd50`. After the prologue, `48 8b 77 08  mov 0x8(%rdi),%rsi` loads the first argument's `ob_type`, at offset 8 of `PyObject` (`Include/object.h`, after the 8-byte `ob_refcnt`), and `mov 0x60(%rsi),%rax` then reads a pointer field of that type object. `BINARY_OP` reaches this function for `+` when no specialised instruction applies (`binary_ops[oparg]`, `Python/bytecodes.c:3382`, with `[NB_ADD] = PyNumber_Add` in `Python/ceval.c:288`), and `PyNumber_Add` first calls `binary_op1`, whose first type read is `Py_TYPE(v)->tp_as_number` (`Objects/abstract.c:855`). That field's offset in `PyTypeObject` was not checked, because `Include/cpython/object.h` is not among the retained sources; only the `ob_type` load is matched to a known offset.

Limits: `strace` adds a ptrace stop to each traced call, so no timings are recorded. The probe ran as root in a container; the mapping names and the PATH walk do not depend on that.

### A24 — Interpreter and thread state as objects with ids, measured

`pycore_create_interpreter` (`Python/pylifecycle.c:623`) builds the runtime's first interpreter: `PyInterpreterState_New` (`Python/pystate.c:719`) takes `id` from `interpreters->next_id` under `HEAD_LOCK`, and for the first interpreter uses the statically allocated `runtime->_main_interpreter` (id 0) rather than allocating. It then copies the configuration into `interp->config`, creates the first thread state with `_PyThreadState_New(interp)` (`pylifecycle.c:653`), binds it to the OS thread with `_PyThreadState_Bind` and creates the GIL. `new_threadstate` (`pystate.c:1385`) increments `interp->threads.next_unique_id`; the first thread state is the interpreter's embedded `_initial_thread` (id 1), later ones are allocated and pushed on the front of `interp->threads.head` (`add_threadstate`, `:1381`). `init_threadstate` (`:1330`) copies the interpreter's recursion limit and points `cframe` at the thread's `root_cframe`; `bind_tstate` (`:241`) records `thread_id = PyThread_get_thread_ident()` and `native_thread_id = PyThread_get_thread_native_id()`. The walk **thread-state** in the Execution walks steps through these lines.

Record `thread-states` in `evidence/gap-probes.json` (Measured execution, ASSISTANT_RUN, `/usr/bin/python3.12`) reads the same fields through the public C API (`PyThreadState_GetID`, `PyThreadState_GetInterpreter`, `PyInterpreterState_GetID`) from the main thread and from two threads started one after the other:

| Thread | thread-state id | interpreter id | `threading.get_native_id()` |
| --- | --- | --- | --- |
| main | 1 | 0 (the main interpreter) | equal to the process ID |
| first worker | 2 | 0 | a new kernel thread ID, listed in `/proc/self/task` |
| second worker, started after the first ended | 3 | 0 | another new kernel thread ID |

Thread-state ids are not reused after a thread ends, because `next_unique_id` only grows. In this run the second worker's `threading.get_ident()` (glibc's `pthread_t`, the address of its thread control block) equalled the first worker's, which is consistent with glibc reusing the finished thread's stack and control block; only the native ID shows that they were different kernel threads. A subinterpreter created afterwards with the 3.12 private module `_xxsubinterpreters` got interpreter id 1. `sys.getrecursionlimit()` returned 1000, the value `init_threadstate` copies into `py_recursion_limit`.

### A25 — Other implementations of the language: what carries over, not executed here

Everything this module measures is CPython 3.12.3. The language reference marks many behaviours as "CPython implementation detail", and those are the ones that change between implementations. The table records what each project documents; none of these implementations was run here. PyPy builds are served from `downloads.python.org`, which this environment cannot reach (attempted with `uv python install pypy@3.11`, refused by the network proxy), so no PyPy measurement exists in the lab.

| Behaviour measured in this module for CPython | What the language guarantees | Other implementations (documentation, not measured) |
| --- | --- | --- |
| Objects freed when the reference count reaches zero; `__del__` runs at that moment (A11–A13) | Only that unreachable objects may be collected; when is unspecified | PyPy and GraalPy use tracing garbage collectors without reference counts, so finalisation happens at a later collection |
| `id()` is the object's address (A11) | A unique integer for the object's lifetime | PyPy's moving collector means addresses are not stable; it computes ids separately |
| Bytecode in `.pyc` files, evaluated by `_PyEval_EvalFrameDefault` (A09, A17) | No bytecode format is part of the language | PyPy compiles hot loops with a tracing JIT; GraalPy runs on the GraalVM Truffle framework; MicroPython has its own compact bytecode |
| C extensions use the CPython C API and ABI tag `cp312` (A10, F5) | Nothing about native extensions | PyPy and GraalPy emulate much of the C API and need wheels built for their own tags (`pp…`, `graalpy…`); MicroPython has its own native-module interface |
| One GIL per interpreter in the default build (A22) | Nothing about threads and parallelism | PyPy also has a GIL; CPython 3.13+ offers a separate free-threaded build |

`sys.implementation.name` (`cpython` in every record here) and the `implementation_name` marker (deep_dependencies) are how code and installers tell these apart.

### A26 — Fetching a bytecode instruction is a native control-flow operation

The [dispatch source walk](#walks/bytecode-dispatch) follows the exact CPython v3.12.3 files `Python/ceval_macros.h`, `opcode_targets.h`, `ceval.c` and `generated_cases.c.h`. This is source inspection, not an instruction trace produced by clicking a control. `Python/bytecodes.c` contains definitions used by the generator; the generated C is what the evaluator includes. Distinguishing those files resolves the missing step between an operand-stack picture and a native executable.

Prerequisites: a frame has a code object and locals-plus slots; `stack_pointer` identifies its operand-stack top; `next_instr` points into the executable code-unit stream. An instruction word has an opcode byte and an operand byte in this version. Inline caches occupy additional code units, so treating every word as another independently executable opcode is incorrect. Instrumentation and specialization can also change the handlers reached.

`NEXTOPARG()` reads `*next_instr` into `opcode` and `oparg`; it does **not** advance that pointer. `DISPATCH()` runs that macro, any applicable low-level tracing, and `DISPATCH_GOTO()`. With computed gotos enabled, the latter performs `goto *opcode_targets[opcode]`: a C array selects a native label within the compiled evaluator. It does not look up a Python function named LOAD_FAST. Without compiler support, `DISPATCH_GOTO()` jumps to `dispatch_opcode`, whose switch includes the same generated handlers. These are build-time branches. Neither the existence of the table nor an old performance comment proves a speedup on the learner's CPU.

`TARGET(op)` marks a handler entry and invokes `INSTRUCTION_START(op)`. In the ordinary non-statistics branch that records `frame->prev_instr` and advances `next_instr`. That makes pointer ownership explicit: decoding observes the current word; entering the handler advances past it; a handler with cache words advances over those too.

For an initialized local, read the generated LOAD_FAST case, not only the DSL definition. It obtains `GETLOCAL(oparg)`, increments ownership, grows the stack by one, stores the reference, then dispatches. The local's pointer is not moved out of its slot. The operand stack holds another reference to the same Python object.

| General operation | Input stack, bottom first | Native handler action | Result state |
| --- | --- | --- | --- |
| LOAD_FAST x | empty | Read local and acquire reference | x |
| LOAD_CONST 1 | x | Read code constant and acquire reference | x, 1 |
| BINARY_OP + | lhs, rhs | Call the selected numeric operation; release inputs | result, or exception cleanup |
| RETURN_VALUE | result | Transfer result and clear/pop frame | Caller receives result |

In generated BINARY_OP, `next_instr` initially names the cache immediately after its instruction. The handler can specialize and redispatch the same operation, or call `binary_ops[oparg](lhs, rhs)`. On ordinary success it replaces the two input references with one result, increments past the cache and dispatches again. A NULL result goes to `pop_2_error`; blindly running RETURN_VALUE afterward would violate the stack/exception contract. Generated BINARY_OP_ADD_INT first guards exact integer types; a guard miss can fall back through deoptimization machinery. A single incompatible argument need not permanently rewrite the specialized instruction. Do not infer despecialization solely from observing a TypeError.

Use `dis.dis(increment, adaptive=True, show_caches=True)` before warm-up, after repeated integer calls and after a string call. Predict separately whether the source/code identity changes, whether the invocation fails and which handler is displayed afterward. The recorded specialization probe shows the first two disassemblies and the failure. `experiments/remediation.py` records an additional before/after-failure observation on its printed runtime. Fused instructions and counters are measured outputs, not fixed lesson constants. This supplies a reproducible observation without claiming to see native branches through the disassembler.

### A27 — Loading an extension and calling its C function are different transitions

The [extension-loader walk](#walks/native-extension-loader) and [native-callable walk](#walks/native-callable-vectorcall) separate two paths that an import smoke test hides. Their implementation baseline is CPython v3.12.3 on POSIX. Windows uses another dynamic-loader path; a wheel-tag check is not a Windows execution test.

FileFinder chooses an ExtensionFileLoader from supported suffixes. Its spec carries a dotted Python name and a filesystem origin. `create_module` delegates to `_imp.create_dynamic`. In `Python/import.c`, `_imp_create_dynamic_impl` first considers extension-cache reuse; an uncached load reaches `_PyImport_LoadDynamicModuleWithSpec` in `Python/importdl.c`. That function derives an initializer name from the final module-name component, obtains the native function and checks what it returns.

On the POSIX branch, `Python/dynload_shlib.c` builds the initializer symbol, calls `dlopen(pathname, flags)` and then `dlsym(handle, funcname)`. The flags come from interpreter state. `dlopen` can fail while mapping/linking an otherwise tag-compatible extension because a dependent shared library or symbol is unavailable. A successful `dlopen` still does not establish that the required Python initializer exists. For the lab's ASCII `_native` module it is `PyInit__native`, with two underscores between Init and native because the short module name itself begins with one.

For the original single-phase specimen, the initializer returns a module created by `PyModule_Create`. Multi-phase extensions can return a module definition instead, followed by creation and applicable execution slots. `_imp.exec_dynamic` participates in that later execution. Do not pretend that calling an initializer, publishing a module in sys.modules and completing every execution slot are one indivisible step. Import failure can occur between them; native process side effects are not rolled back by removing a Python cache entry.

The native workbench case now supplies a controlled counterexample: keep the installed shared-object bytes fixed and request them through `spec_from_file_location('trace_probe._wrong_name', original_path)`. Constructing that module must look for `PyInit__wrong_name`. The actual recorded ImportError names that missing export. This isolates spec-name/symbol agreement from compilation, dependency resolution and wheel compatibility; it does not require corrupting a binary or loading a foreign artifact. Each run is disposable and its commands/output are recorded separately.

Once loading succeeds, `_native.add_one` is a Python-visible C callable. Its fixed PyMethodDef uses METH_O. `PyCMethod_New` in `Objects/methodobject.c` selects `cfunction_vectorcall_O` for that flag. This adapter rejects keyword arguments and checks that exactly one positional argument was supplied before it enters the specimen's C body. Other flags use different adapters; VARARGS is not interchangeable with METH_O.

A correct-arity call enters `add_one(self, value)`. It creates an owned integer reference, calls `PyNumber_Add(value, one)`, decrements the temporary integer and returns the result. This is Python's numeric protocol, not conversion to a C machine integer followed by one native ADD. With an integer it returns a new result reference; with an unsuitable string operand it returns NULL with a Python exception set. The adapter carries that error back to the evaluator. The native-case probe exercises both inputs. A zero-argument arity error would arise earlier, in the adapter, and should not be attributed to PyNumber_Add.

The method-table argument is borrowed during the call; ownership of the temporary integer belongs to the C body. Neither extension loading nor METH_O releases the GIL automatically. Explicit native code and runtime contracts determine any detachment. The walk establishes these call and ownership decisions from source; it does not establish universal native parallelism or exact instruction costs.
