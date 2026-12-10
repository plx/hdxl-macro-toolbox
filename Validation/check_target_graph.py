#!/usr/bin/env python3
"""Check `swift package dump-package` output; --self-test mutates each forbidden edge."""
import argparse, copy, json, re, shutil, subprocess, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {
    'MacroToolboxModels': {'ValueTransflection'},
    'MacroToolboxSyntax': {'MacroToolboxModels', 'SwiftSyntax', 'SwiftParser', 'SwiftSyntaxBuilder', 'SwiftBasicFormat'},
    'MacroToolbox': {'MacroToolboxModels', 'MacroToolboxSyntax', 'SwiftSyntax', 'SwiftParser', 'SwiftSyntaxBuilder', 'SwiftSyntaxMacros', 'SwiftDiagnostics'},
    'MacroToolboxTransflection': {'MacroToolboxModels', 'MacroToolboxSyntax', 'MacroToolbox', 'ValueTransflection', 'ExpansionTimeTransflection', 'SwiftSyntax', 'SwiftSyntaxMacros', 'SwiftDiagnostics'},
    'BridgeTestModels': {'MacroToolboxModels', 'ValueTransflection'},
    'TransflectionBridgeTests': {'BridgeTestModels', 'MacroToolboxModels', 'MacroToolboxSyntax', 'MacroToolbox', 'MacroToolboxTransflection', 'ValueTransflection', 'ExpansionTimeTransflection', 'SwiftSyntax', 'SwiftParser', 'SwiftSyntaxBuilder', 'SwiftSyntaxMacros', 'SwiftDiagnostics', 'SwiftSyntaxMacroExpansion'},
    'MacroToolboxMacros': {'MacroToolboxMacrosPlugin', 'MacroToolboxModels'},
    'MacroToolboxMacrosPlugin': {'MacroToolbox', 'MacroToolboxModels', 'MacroToolboxSyntax', 'SwiftSyntax', 'SwiftParser', 'SwiftSyntaxBuilder', 'SwiftSyntaxMacros', 'SwiftCompilerPlugin', 'SwiftDiagnostics'},
    'MacroToolboxMacrosClient': {'MacroToolboxMacros', 'MacroToolboxModels'},
    'MacroToolboxTestSupport': set(),
    'MacroToolboxTests': {'MacroToolbox', 'MacroToolboxModels', 'MacroToolboxSyntax', 'MacroToolboxTestSupport'},
    'FieldAnalysisPublicTests': {'MacroToolboxModels', 'MacroToolboxSyntax', 'SwiftSyntax', 'SwiftParser'},
}

def dependency_name(dependency):
    for kind in ['byName', 'target', 'product']:
        if kind in dependency:
            return dependency[kind][0]
    raise AssertionError(f'Unrecognized dependency: {dependency}')

def check(manifest, core=None):
    errors = []
    targets = {t['name']: t for t in manifest['targets']}
    for required in ALLOWED:
        if required not in targets: errors.append(f'Missing target {required}')
    for name, target in targets.items():
        if name not in ALLOWED:
            errors.append(f'Uninventoried target {name}'); continue
        for dependency in target.get('dependencies', []):
            dep = dependency_name(dependency)
            if dep not in ALLOWED[name]: errors.append(f'Forbidden edge {name} -> {dep}')
    # Test-only edges and renamed aliases must not smuggle in the downstream generator package.
    if 'hdxl-macro-transflection-macros' in json.dumps(manifest.get('dependencies', [])).lower():
        errors.append('Toolbox must not depend on the downstream derivation package')
    if targets.get('MacroToolboxMacrosPlugin', {}).get('type') != 'macro':
        errors.append('The declaration wrapper dependency must be a compiler-host macro target')
    if core is not None:
        if 'toolbox' in json.dumps(core.get('dependencies', [])).lower():
            errors.append('Core must not depend back on toolbox')
        if 'hdxl-macro-transflection-macros' in json.dumps(core.get('dependencies', [])).lower():
            errors.append('Core must not depend on the downstream derivation package')
        for target in core['targets']:
            for dep in target.get('dependencies', []):
                if 'toolbox' in dependency_name(dep).lower():
                    errors.append(f'Core reverse edge {target["name"]} -> {dependency_name(dep)}')
                if dependency_name(dep).startswith('MacroTransflection'):
                    errors.append(f'Core derivation edge {target["name"]} -> {dependency_name(dep)}')
    return errors

# Import statements are matched in two passes, and the module names are combined:
# - In the source with comments and string-literal contents blanked out (`code_only`), so that
#   imports split across lines or around comments are found. Statements start a line or follow `;`.
# - In the raw source, at line starts only, so that a mistake by the small lexer below can never
#   hide a plain import. A line inside a block comment or multi-line string literal that starts
#   with `import` is therefore reported too: the scan errs toward rejecting.
# Attributes (`@_exported`, `@preconcurrency`, `@_spi(Name)`, ...) and access levels may appear in
# any order, with or without spaces; any whitespace, newlines included, may separate the tokens.
# An optional import kind and a dotted or backticked module path follow. Only the top-level module
# name is captured.
_IMPORT_TAIL = (
    r'(?:(?:@\w+(?:\s*\([^)]*\))?|\b(?:public|package|internal|fileprivate|private)\b)\s*)*'
    r'\bimport\b\s*'
    r'(?:\b(?:typealias|struct|class|enum|protocol|let|var|func)\b\s*)?'
    r'`?(\w+)'
)
CODE_IMPORT_STATEMENT = re.compile(r'(?:^|;)\s*' + _IMPORT_TAIL, re.M)
RAW_IMPORT_LINE = re.compile(r'^[ \t]*' + _IMPORT_TAIL, re.M)

_LEXICAL = re.compile(r'//|/\*|#*"')
_STRING_OPEN = re.compile(r'(#*)("""|")')

def _skip_block_comment(text, i):
    """Return the index after the (possibly nested) block comment that starts at i."""
    depth, n = 0, len(text)
    while i < n:
        if text.startswith('/*', i): depth += 1; i += 2
        elif text.startswith('*/', i):
            depth -= 1; i += 2
            if depth == 0: return i
        else: i += 1
    return n

def _skip_string(text, i):
    """Return the index after the plain, multi-line or raw string literal that starts at i."""
    opening = _STRING_OPEN.match(text, i)
    pounds, quote = opening.group(1), opening.group(2)
    close, escape, i, n = quote + pounds, '\\' + pounds, opening.end(), len(text)
    while i < n:
        if text.startswith(close, i): return i + len(close)
        if text.startswith(escape, i):
            i += len(escape)
            i = _skip_interpolation(text, i + 1) if text.startswith('(', i) else i + 1
        elif quote == '"' and text[i] == '\n': return i
        else: i += 1
    return n

def _skip_interpolation(text, i):
    """Return the index after the `)` that closes an interpolation whose body starts at i."""
    depth, n = 0, len(text)
    while i < n:
        if text.startswith('//', i):
            end = text.find('\n', i); i = n if end < 0 else end
        elif text.startswith('/*', i): i = _skip_block_comment(text, i)
        elif _STRING_OPEN.match(text, i): i = _skip_string(text, i)
        elif text[i] == '(': depth += 1; i += 1
        elif text[i] == ')':
            if depth == 0: return i + 1
            depth -= 1; i += 1
        else: i += 1
    return n

def code_only(text):
    """The source with comments and string-literal contents blanked out; line breaks are kept."""
    out, i, n = [], 0, len(text)
    while i < n:
        found = _LEXICAL.search(text, i)
        if not found:
            out.append(text[i:]); break
        start = found.start()
        out.append(text[i:start])
        if found.group() == '//':
            end = text.find('\n', start); end = n if end < 0 else end
            out.append(' ')
        elif found.group() == '/*':
            end = _skip_block_comment(text, start)
            out.append(' ' + '\n' * text.count('\n', start, end))
        else:
            end = _skip_string(text, start)
            out.append('""' + '\n' * text.count('\n', start, end))
        i = end
    return ''.join(out)

# Scanned folders (relative to the package root) and the modules each may import.
SOURCE_IMPORT_RULES = [
    ('Sources/MacroToolboxModels', {'ValueTransflection'}, 'Forbidden import'),
    ('Sources/MacroToolboxSyntax', {'MacroToolboxModels','SwiftSyntax','SwiftParser','SwiftSyntaxBuilder','SwiftBasicFormat'}, 'Forbidden import'),
    ('Sources/MacroToolboxMacros', {'MacroToolboxModels'}, 'Forbidden import'),
    ('Tests/BridgeTestModels', {'MacroToolboxModels', 'ValueTransflection'}, 'Forbidden pure fixture import'),
]

def imported_modules(text):
    found = RAW_IMPORT_LINE.findall(text) + CODE_IMPORT_STATEMENT.findall(code_only(text))
    return list(dict.fromkeys(found))

def check_sources(root=ROOT):
    errors = []
    for folder, allowed, label in SOURCE_IMPORT_RULES:
        for path in sorted((root/folder).rglob('*.swift')):
            for module in imported_modules(path.read_text()):
                if module not in allowed: errors.append(f'{label} {path.relative_to(root)} -> {module}')
    return errors

# Each spelling must be reported. `{m}` is a module the scanned folder must not import.
FORBIDDEN_IMPORT_FORMS = [
    'import {m}', '  import {m}', 'public import {m}', 'package import {m}', 'internal import {m}',
    'fileprivate import {m}', 'private import {m}', '@_exported import {m}',
    '@preconcurrency import {m}', '@_implementationOnly import {m}', '@testable import {m}',
    '@_spi(Probe) import {m}', '@preconcurrency public import {m}', '@_exported\nimport {m}',
    'import struct {m}.Probe', 'import {m}.Probe', 'import `{m}`', 'import Swift; import {m}',
    '#if canImport({m})\nimport {m}\n#endif',
    'import\n{m}', '@_exported import\n  {m}', 'import struct\n{m}.Probe', 'import`{m}`',
    '@preconcurrency import`{m}`', '@_spi(Probe)@preconcurrency import {m}',
    '@_spi(\nProbe\n) import {m}', 'import /* c */ {m}', '/* c */ import {m}',
    '/* a /* nested */ b */ import {m}', '@preconcurrency /* c */ import {m}',
    'let s = "a \\(f("b"))"; import {m}', 'let r = #"q"#; import {m}',
]
# Comments, string literals and identifiers that merely contain `import` must not be reported.
HARMLESS_IMPORT_TEXT = [
    '// import {m}', '/// @_exported import {m}', 'let importer = "{m}"', '// a; import {m}',
    '/* import {m} */', '/* a /* b */ import {m} */', 'let s = "import {m}"',
    'let s = "x; import {m}"',
]

def source_self_test():
    cases = []
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        for folder, _, _ in SOURCE_IMPORT_RULES:
            shutil.copytree(ROOT/folder, root/folder)
        assert check_sources(root) == check_sources(), 'Copied sources must scan like the originals'
        baseline = set(check_sources(root))
        for folder, allowed, _ in SOURCE_IMPORT_RULES:
            forbidden = 'SwiftDiagnostics' if 'SwiftSyntax' in allowed else 'SwiftSyntax'
            probe = root/folder/'ZZImportProbe.swift'
            for form in FORBIDDEN_IMPORT_FORMS:
                probe.write_text(form.format(m=forbidden) + '\n')
                new = set(check_sources(root)) - baseline
                assert any(error.endswith(f'-> {forbidden}') for error in new), f'Guard missed {folder}: {form!r}'
                cases.append(f'{folder} source: {form!r}')
            for text in HARMLESS_IMPORT_TEXT:
                probe.write_text(text.format(m=forbidden) + '\n')
                assert set(check_sources(root)) == baseline, f'Guard misread {folder}: {text!r}'
                cases.append(f'{folder} source ignores: {text!r}')
            probe.unlink()
    return cases

def self_test(manifest, core):
    cases = []
    for source, destinations in {
        'MacroToolboxModels': ['MacroToolboxTransflection','SwiftSyntax','SwiftDiagnostics','SwiftSyntaxMacros','MacroToolboxSyntax','MacroToolbox','MacroToolboxMacros','ExpansionTimeTransflection','MacroTransflectionMacros'],
        'MacroToolboxSyntax': ['MacroToolboxTransflection','ExpansionTimeTransflection','MacroToolbox','MacroToolboxMacros','SwiftSyntaxMacros','SwiftCompilerPlugin','SwiftDiagnostics','MacroTransflectionMacros'],
        'MacroToolboxMacros': ['MacroToolboxTransflection','MacroToolbox','MacroToolboxSyntax','SwiftSyntax','SwiftDiagnostics','SwiftSyntaxMacros','ExpansionTimeTransflection'],
        'MacroToolboxMacrosClient': ['MacroToolboxTransflection','MacroToolbox','MacroToolboxSyntax','SwiftSyntax'],
        'MacroToolbox': ['MacroToolboxTransflection','MacroTransflectionMacros'],
        'MacroToolboxTransflection': ['MacroTransflectionMacros', 'MacroToolboxMacros'],
        'BridgeTestModels': ['SwiftSyntax', 'SwiftDiagnostics', 'ExpansionTimeTransflection', 'MacroToolboxTransflection', 'MacroToolbox'],
        'TransflectionBridgeTests': ['MacroTransflectionMacros'],
        'MacroToolboxTests': ['MacroTransflectionMacros'],
        'FieldAnalysisPublicTests': ['MacroToolbox', 'MacroToolboxMacros', 'SwiftSyntaxMacros', 'MacroTransflectionMacros'],
    }.items():
        for destination in destinations:
            mutated=copy.deepcopy(manifest)
            next(t for t in mutated['targets'] if t['name']==source)['dependencies'].append({'byName':[destination,None]})
            assert check(mutated,core),f'Guard missed {source} -> {destination}'
            cases.append(f'{source} -> {destination}')
    mutated=copy.deepcopy(manifest);mutated['dependencies'].append({'url':'https://github.com/plx/hdxl-macro-transflection-macros'})
    assert check(mutated,core);cases.append('Toolbox package -> derivation package')
    mutated=copy.deepcopy(manifest);next(t for t in mutated['targets'] if t['name']=='MacroToolboxMacrosPlugin')['type']='regular'
    assert check(mutated,core);cases.append('Plugin changed to ordinary target')
    for source in ['ValueTransflection','ExpansionTimeTransflection']:
        mutated=copy.deepcopy(core)
        next(t for t in mutated['targets'] if t['name']==source)['dependencies'].append({'byName':['MacroToolbox',None]})
        assert check(manifest,mutated);cases.append(f'{source} -> MacroToolbox')
    mutated=copy.deepcopy(core);mutated['dependencies'].append({'url':'https://github.com/plx/hdxl-macro-toolbox'})
    assert check(manifest,mutated);cases.append('Core package -> toolbox package')
    mutated=copy.deepcopy(core);mutated['dependencies'].append({'url':'https://github.com/plx/hdxl-macro-transflection-macros'})
    assert check(manifest,mutated);cases.append('Core package -> derivation package')
    for source in ['ValueTransflection','ExpansionTimeTransflection']:
        mutated=copy.deepcopy(core)
        next(t for t in mutated['targets'] if t['name']==source)['dependencies'].append({'byName':['MacroTransflectionMacros',None]})
        assert check(manifest,mutated);cases.append(f'{source} -> MacroTransflectionMacros')
    mutated=copy.deepcopy(core)
    mutated['targets'].append({'name':'ReverseEdgeProbeTests','type':'test','dependencies':[{'byName':['MacroTransflectionMacros',None]}]})
    assert check(manifest,mutated);cases.append('Core test-only target -> MacroTransflectionMacros')
    cases.extend(source_self_test())
    return cases

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path)
    parser.add_argument('--core-manifest',type=Path)
    parser.add_argument('--self-test',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    manifest=json.loads(args.manifest.read_text()) if args.manifest else json.loads(subprocess.check_output(['swift','package','dump-package'],cwd=ROOT))
    core=json.loads(args.core_manifest.read_text()) if args.core_manifest else {'targets':[{'name':'ValueTransflection','dependencies':[]},{'name':'ExpansionTimeTransflection','dependencies':[{'byName':['ValueTransflection',None]}]}],'dependencies':[]}
    errors=check(manifest,core)+check_sources()
    report={'status':'failed' if errors else 'passed','errors':errors,'core_manifest_checked':str(args.core_manifest) if args.core_manifest else None,'targets':{t['name']:[dependency_name(d) for d in t['dependencies']] for t in manifest['targets']}}
    if args.self_test:report['mutation_checks']=self_test(manifest,core)
    if args.output:args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    if errors:raise SystemExit(1)

if __name__=='__main__':main()
