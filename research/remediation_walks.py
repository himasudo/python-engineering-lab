"""Index the pinned dispatch, extension and configuration paths added after independent review.

This edits only maintained walk/index JSON. It neither runs these functions nor
replaces captured evidence. Full source provenance lives in sources/remediation-provenance.json.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def step(project, path, symbol, explanation, inputs, outputs, failure):
    version = 'v3.12.3' if project == 'cpython' else '84.2.1'
    source = f'sources/{"cpython-3.12.3" if project == "cpython" else "setuptools-84.2.1"}/{path}'
    raw = (ROOT / source).read_bytes()
    lines = raw.decode().splitlines()
    line = next(i for i, text in enumerate(lines) if text.lstrip().startswith(symbol))
    upstream = f'https://github.com/{"python/cpython/blob/v3.12.3" if project == "cpython" else "pypa/setuptools/blob/v84.2.1"}/{path}#L{line+1}'
    return {'path': path, 'source_file': source, 'version': version, 'symbol': symbol,
            'line': line + 1, 'excerpt': '\n'.join(lines[max(0, line-1):line+24]),
            'sha256': hashlib.sha256(raw).hexdigest(), 'url': upstream,
            'explanation': explanation, 'inputs': inputs, 'state': explanation,
            'outputs': outputs, 'failure_boundary': failure,
            'evidence': 'Source-code inspection; no debugger execution is implied'}


def cp(path, symbol, explanation, inputs, outputs, failure):
    return step('cpython', path, symbol, explanation, inputs, outputs, failure)


def st(path, symbol, explanation, inputs, outputs, failure):
    return step('setuptools', path, symbol, explanation, inputs, outputs, failure)


def walk(ident, title, steps, scope):
    return {'id': ident, 'title': title, 'version': steps[0]['version'], 'path': steps[0]['path'],
            'source_file': steps[0]['source_file'], 'steps': steps, 'scope': scope,
            'evidence': 'Pinned source inspection; representative branch, not a measured call stack'}


def main():
    dispatch = walk('bytecode-dispatch', 'Instruction word → target → stack operation → next dispatch', [
        cp('Python/ceval_macros.h', '#define NEXTOPARG()', 'Read the code unit at next_instr into opcode and oparg; this macro does not advance next_instr.', 'A valid frame code-unit pointer', 'An opcode byte and operand byte', 'The evaluator must maintain instruction/cache boundaries.'),
        cp('Python/ceval_macros.h', '#define DISPATCH()', 'Decode the next instruction, optionally trace it, then transfer through DISPATCH_GOTO.', 'next_instr, frame and operand stack', 'Control enters the selected opcode handler', 'Tracing/instrumentation is part of the selected build path.'),
        cp('Python/ceval_macros.h', '#  define DISPATCH_GOTO() goto *opcode_targets', 'Computed-goto builds index a table of native labels, not Python function objects.', 'opcode and the generated label table', 'A native indirect branch', 'Compiler support selects this branch; it is not a Python language guarantee.'),
        cp('Python/ceval_macros.h', '#  define DISPATCH_GOTO() goto dispatch_opcode', 'Without computed gotos the evaluator returns to its shared switch dispatch.', 'The same decoded opcode/operand', 'Control at dispatch_opcode in ceval.c', 'This is a compile-time alternative, not a different operand-stack contract.'),
        cp('Python/ceval.c', 'dispatch_opcode:', 'The switch includes the generated C cases that implement bytecode definitions.', 'opcode, oparg, frame and stack_pointer', 'A generated handler executes', 'Do not confuse bytecodes.c DSL definitions with the compiled generated C.'),
        cp('Python/generated_cases.c.h', 'TARGET(LOAD_FAST) {', 'Read an initialized local, own a reference, grow the operand stack and dispatch again. TARGET advances the instruction pointer through INSTRUCTION_START.', 'GETLOCAL(oparg)', 'One additional stack reference', 'An uninitialized-local check uses a different opcode path.'),
        cp('Python/generated_cases.c.h', 'TARGET(BINARY_OP) {', 'Read two operands; specialize or call binary_ops[oparg], release operands, replace them with the result and skip the cache code unit.', 'lhs, rhs, operation argument and inline cache', 'One result or pop_2_error', 'A NULL C result takes the exception path, not the next normal instruction.'),
        cp('Python/generated_cases.c.h', 'TARGET(BINARY_OP_ADD_INT) {', 'Guard exact integer operands before using the specialized addition path.', 'Two Python references and specialization state', 'Integer addition or deoptimization', 'A type miss is not source recompilation and one miss need not permanently despecialize the code.'),
        cp('Python/generated_cases.c.h', 'TARGET(RETURN_VALUE) {', 'Transfer the owned return value, clear/pop the callee frame and resume its caller.', 'Result reference and interpreter frame linkage', 'Caller stack receives the result', 'Frame cleanup and tracing have their own control-flow boundaries.'),
    ], 'CPython v3.12.3 normal evaluator branches. No cycle-count or universal performance claim; measurements use their printed runtime.')
    native = walk('native-extension-loader', 'Extension spec → dlopen/dlsym → PyInit → module execution', [
        cp('Lib/importlib/_bootstrap_external.py', 'class ExtensionFileLoader(', 'A FileFinder-selected loader carries the dotted import name and actual shared-library path.', 'A compatible extension suffix and file path', 'An ExtensionFileLoader/ModuleSpec', 'Filename compatibility does not prove native dependencies or initialization will succeed.'),
        cp('Lib/importlib/_bootstrap_external.py', '_imp.create_dynamic, spec)', 'create_module delegates construction to the interpreter extension machinery.', 'The ModuleSpec', 'A module object or module-definition-based creation', 'A failure here precedes ordinary module-body completion.'),
        cp('Python/import.c', '_imp_create_dynamic_impl(PyObject', 'Consult the extension cache, then load a new dynamic module when no reusable extension exists.', 'spec.name, spec.origin and optional file', 'Cached extension or dynamic-loader result', 'Cache reuse differs from re-running a fresh PyInit function.'),
        cp('Python/importdl.c', '_PyImport_LoadDynamicModuleWithSpec(PyObject', 'Derive the encoded final name and initialization symbol, resolve it, call it and check the C extension result contract.', 'Dotted spec name and shared-object path', 'Single-phase module or multi-phase definition handling', 'Missing PyInit symbol, NULL without an exception and incompatible subinterpreters are distinct failures.'),
        cp('Python/dynload_shlib.c', 'handle = dlopen(pathname, dlopenflags);', 'The POSIX dynamic loader maps/links this shared object using interpreter-selected dlopen flags.', 'Shared object path and flags', 'A library handle, or an ImportError derived from dlerror', 'Missing external libraries or unresolved symbols can fail despite an eligible wheel tag.'),
        cp('Python/dynload_shlib.c', 'p = (dl_funcptr) dlsym(handle, funcname);', 'Look up the exact export name; an ASCII _native module expects PyInit__native.', 'Handle and computed initialization symbol', 'An initialization function pointer or NULL', 'Renaming an import does not rename the symbol inside the binary.'),
        cp('Python/import.c', '_imp_exec_dynamic_impl(PyObject', 'Execute remaining module initialization for the created extension module.', 'The module object', 'Completion of applicable multi-phase exec slots', 'Module construction and module execution are separate protocol operations.'),
    ], 'Pinned POSIX loader path. The fixed native specimen is single-phase; multi-phase branches are identified, not falsely measured.')
    callable_walk = walk('native-callable-vectorcall', 'METH_O → vectorcall wrapper → fixed C function → Python result', [
        cp('Objects/methodobject.c', 'PyCMethod_New(PyMethodDef', 'Inspect the method flags and select a calling adapter. METH_O selects cfunction_vectorcall_O; VARARGS can use tp_call.', 'PyMethodDef flags and C function pointer', 'A callable with the correct adapter', 'Invalid combinations raise SystemError rather than silently changing the C signature.'),
        cp('Objects/methodobject.c', 'cfunction_vectorcall_O(', 'Reject keyword arguments and require exactly one positional argument before calling the native function.', 'Vectorcall argument array, nargsf and keyword names', 'One-argument native call or TypeError', 'Arity failure occurs before the fixed C function body.'),
        cp('Objects/methodobject.c', 'meth, PyCFunction_GET_SELF(func), args[0]);', 'Call the stored native function through its adapter with self and one borrowed argument.', 'The wrapped C function and Python argument', 'A new owned result or NULL with an exception', 'Native code must follow reference and exception contracts; it does not release the GIL automatically.'),
        cp('Objects/abstract.c', 'PyNumber_Add(PyObject', 'The fixed add_one specimen calls the Python numeric protocol, not a raw C integer addition.', 'The argument and an owned integer 1', 'Numeric result or a Python exception', 'A string argument can reach this boundary and fail after correct arity validation.'),
    ], 'Representative METH_O path for the original _native.add_one specimen. Other method flag conventions have different adapters.')
    config = walk('setuptools-config-consumer', 'TOML → validation/expansion → Distribution state → commands', [
        st('setuptools/config/pyprojecttoml.py', 'def apply_configuration(', 'Read/expand the configuration and apply it to the existing Distribution.', 'Distribution instance and pyproject path', 'Updated Distribution', 'TOML parsing alone is not backend acceptance.'),
        st('setuptools/config/pyprojecttoml.py', 'asdict = load_file(filepath) or {}', 'Parse project and setuptools tables; unrelated tool tables are not interpreted as backend configuration.', 'TOML file bytes', 'Typed dictionaries', 'Malformed TOML differs from schema-invalid data.'),
        st('setuptools/config/pyprojecttoml.py', 'validate(subset, filepath)', 'Validate the backend-relevant subset after setting applicable defaults.', 'Project table and setuptools settings', 'Validated configuration or a configuration error', 'The separate field-owner probe calls the compiled validator directly, not this full loading path.'),
        st('setuptools/config/pyprojecttoml.py', 'def _expand_packages(self):', 'Expand an explicit find directive against the root and fill package-dir; lists and absent settings follow other paths.', 'where/include/exclude/namespaces', 'Package list and mapping used by commands', 'A discovery result still does not establish a successful wheel build.'),
        st('setuptools/config/_apply_pyprojecttoml.py', 'def _apply_project_table(', 'Normalize field names, reconcile dynamic ownership and translate values into Distribution metadata/configuration.', 'Parsed/expanded project fields', 'Metadata fields, requirements and entry points', 'A declaration both static and dynamic is a separate ownership error.'),
        st('setuptools/config/_apply_pyprojecttoml.py', 'def _apply_tool_table(', 'Apply setuptools-owned settings rather than treating them as standardized project metadata.', 'tool.setuptools', 'Distribution and command configuration', 'Another tool owns pytest/mypy/Ruff semantics.'),
    ], 'Setuptools 84.2.1 from the retained wheel. Dynamic/cmdclass imports are identified in source but dropped by the bounded browser discovery inspector.')
    for file, additions in [('execution_walks.json', [dispatch, native, callable_walk]), ('packaging_walks.json', [config])]:
        path = ROOT / 'content' / file
        doc = json.loads(path.read_text())
        rows = doc if isinstance(doc, list) else doc['walks']
        ids = {w['id'] for w in additions}
        rows[:] = [w for w in rows if w['id'] not in ids] + additions
        path.write_text(json.dumps(doc, indent=2) + '\n')
    provenance = ROOT / 'sources/remediation-provenance.json'
    doc = json.loads(provenance.read_text())
    for row in doc:
        if row['project'] == 'setuptools':row['license'] = 'sources/setuptools-84.2.1/licenses/LICENSE'
    provenance.write_text(json.dumps(doc, indent=2) + '\n')


if __name__ == '__main__':
    main()
