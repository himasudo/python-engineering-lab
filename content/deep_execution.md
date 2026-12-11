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

The local `strace` recipe can expose process-related calls and file/mapping operations. This execution workspace previously denied ptrace, so no successful syscall trace is claimed. On a local Linux machine that permits tracing an ordinary child, preserve stderr and the selected executable version. Do not weaken a tracing protection to obtain a teaching artifact. A shell's own tracing output exposes shell operations, not a full kernel or CPython execution trace.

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

#### Mechanism from an instruction's address to a memory access

The CPU's program counter identifies an instruction address in the executing process's virtual-address context. On a conventional MMU-based system, address translation uses page-table state selected by the kernel and caches translations in the TLB. Page-table entries associate virtual pages with physical frames and permissions, or describe an address for which a translation is not currently present. The exact page-table format is architecture-specific; the Python language does not define it.

A user-mode instruction does not ordinarily write arbitrary kernel page tables to make an invalid pointer safe. The kernel manages process memory mappings and handles faults. Context switching preserves/restores execution context; an interpreter scheduling operation inside one thread is not necessarily an OS context switch.

`/proc/self/maps` describes virtual mappings with address ranges, permissions, offsets and backing information. Those are **virtual** addresses. ASLR can change placement across launches. Two processes can map the same file-backed library at different virtual positions and still share physical backing pages where appropriate. A mapping in one process does not establish a globally unique physical address for a Python object.

#### Demand paging and fault categories

Mapping a region does not necessarily allocate and populate every backing page immediately. First access can trigger a page fault. The kernel evaluates whether the access is valid under the region and permission rules. It may instantiate zero-filled backing, bring file data into memory, establish a mapping to an existing cached page, perform copy-on-write, or reject the access. A normal demand-paging fault is not synonymous with a process crash.

A minor-fault count and major-fault count are accounting observations. A major fault generally involves I/O; a minor fault can be resolved without such I/O. These counts are influenced by filesystem/page-cache state, previous accesses, process startup and other work. One Python allocation is not guaranteed to correspond to exactly one fault. Many small Python allocations can be satisfied from an already resident allocator pool without entering the kernel.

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

CPython 3.11 and later introduced execution paths where ordinary Python-to-Python calls can enter another interpreter frame without a fresh recursive C evaluator invocation for each call. Native stack frames still exist for C execution, but a Python frame chain is not a guaranteed one-to-one map onto native call frames. Extension callbacks and other paths can also cross back into Python. A debugger must identify which stack representation it is showing.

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

Do not use ctypes to read an arbitrary id as a guessed structure merely to obtain a dramatic memory picture. A wrong layout or lifetime assumption can crash the process. Prefer pinned C definitions, a deliberately compiled type-aware extension, debugger inspection of a matching build where permitted, and ordinary Python-level observations.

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
