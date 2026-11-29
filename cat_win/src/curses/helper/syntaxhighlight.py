"""
syntaxhighlight
"""

import builtins
import keyword
import re

TOKEN_KEYWORD = 'keyword'
TOKEN_BUILTIN = 'builtin'
TOKEN_NUMBER  = 'number'
TOKEN_COMMENT = 'comment'
TOKEN_STRING  = 'string'

TYPE_DELIMITER     = 'delimiter'
TYPE_COMMENT       = 'comment'
TYPE_SIMPLE_STRING = 'simple_string'


_SYNTAXHIGHLIGHTERS = {}
_HL_NAME_BY_KEY = {}
_HL_EXT_BY_NAME = {}


class SyntaxHighlighter:
    """
    Generic syntax highlighter builder and tokenizer.

    Public API:
    - tokenize_line(line, state=None) -> (tokens, new_state)
        where tokens = [(start_idx, end_idx, token_type), ...]
    - get_plugin(language_key/extension) -> SyntaxHighlighter | None

    - @static register(...)
    """
    _plugins_by_name = {}
    _plugins_by_extension = {}
    _plugins_by_filename = {}
    _extensions_by_name = {}

    def __init__(
        self,
        name: str,
        plain_pattern,
        plain_group_to_token: dict,
        simple_string_pattern,
        line_comment_prefixes: tuple,
        multiline_delimiters: tuple,
        multiline_end_map: dict,
        delimiter_escape_char: str,
        state_token_map: dict,
        token_color_map: dict,
    ) -> None:
        self.name = name
        self.plain_pattern = plain_pattern
        self.plain_group_to_token = plain_group_to_token
        self.simple_string_pattern = simple_string_pattern
        self.line_comment_prefixes = line_comment_prefixes
        self.multiline_delimiters = multiline_delimiters
        self.multiline_end_map = multiline_end_map
        self.delimiter_escape_char = delimiter_escape_char
        self.state_token_map = state_token_map
        self.token_color_map = token_color_map

    def __eq__(self, other):
        if not isinstance(other, SyntaxHighlighter):
            return NotImplemented
        return (
            self.plain_pattern == other.plain_pattern and
            self.plain_group_to_token == other.plain_group_to_token and
            self.simple_string_pattern == other.simple_string_pattern and
            self.line_comment_prefixes == other.line_comment_prefixes and
            self.multiline_delimiters == other.multiline_delimiters and
            self.multiline_end_map == other.multiline_end_map and
            self.delimiter_escape_char == other.delimiter_escape_char and
            self.state_token_map == other.state_token_map and
            self.token_color_map == other.token_color_map
        )

    @staticmethod
    def register(
            name: str,
            extensions: tuple,
            filenames: tuple = (),
            lex_keywords: tuple = (),
            lex_keywords_case_insensitive: bool = False,
            lex_builtins: tuple = (),
            lex_builtins_case_insensitive: bool = False,
            number_pattern: str = None,
            extra_plain_patterns: tuple = (),
            extra_group_to_token: dict = None,
            simple_string_pattern=None,
            line_comment_prefixes: tuple = (),
            multiline_delimiters: tuple = (),
            multiline_end_delimiters: dict = None,
            multiline_delimiters_case_insensitive: bool = False,
            state_token_map: dict = None,
            delimiter_escape_char: str = '\\',
            token_color_map: dict = None,
    ) -> None:
        """
        register a syntax highlighter plugin for a language, identified by name and/or file extensions.

        Parameters:
        name (str):
            Unique name for the plugin/language. Used for lookup and display.
        extensions (tuple):
            File extensions associated with this language (e.g. '.py', '.java'). Used for lookup.
        lex_keywords (tuple):
            List of keywords to highlight.
        lex_keywords_case_insensitive (bool):
            Whether keyword matching should be case-insensitive.
        lex_builtins (tuple):
            List of built-in identifiers to highlight.
        lex_builtins_case_insensitive (bool):
            Whether built-in identifier matching should be case-insensitive.
        number_pattern (str):
            Regular expression pattern for matching numbers.
        extra_plain_patterns (tuple):
            Additional patterns for plain text tokens.
        extra_group_to_token (dict):
            Mapping of additional regex groups to token types.
        simple_string_pattern (str):
            Regular expression pattern for matching simple strings.
        line_comment_prefixes (tuple):
            Prefixes for line comments.
        multiline_delimiters (tuple):
            Delimiters for multiline structures (e.g. comments, multiline strings).
        multiline_end_delimiters (dict):
            Mapping of multiline delimiters to their end delimeter.
        multiline_delimiters_case_insensitive (bool):
            Whether multiline delimiter matching should be case-insensitive.
        state_token_map (dict):
            Mapping of states to token types.
        delimiter_escape_char (str):
            Character used to escape delimiters.
        token_color_map (dict):
            Mapping of token types to colors.
        """
        if not name:
            raise ValueError("register requires 'name'")
        if not extensions:
            raise ValueError("register requires 'extensions'")

        plain_pattern, group_to_token = SyntaxHighlighter._build_plain_regex_and_tokens(
            lex_keywords=lex_keywords,
            lex_keywords_case_insensitive=lex_keywords_case_insensitive,
            lex_builtins=lex_builtins,
            lex_builtins_case_insensitive=lex_builtins_case_insensitive,
            number_pattern=number_pattern,
            extra_plain_patterns=extra_plain_patterns,
            extra_group_to_token=extra_group_to_token or {}
        )

        multiline_end_delimiters = multiline_end_delimiters or {}
        if not multiline_delimiters and multiline_end_delimiters:
            multiline_delimiters = tuple(multiline_end_delimiters.keys())

        _state_token_map_str = state_token_map or {}
        compiled_delimiters = []
        compiled_end_map = {}
        compiled_state_token_map = {}
        for delimiter_str in multiline_delimiters:
            if multiline_delimiters_case_insensitive:
                start_compiled = re.compile(f'(?i:{delimiter_str})')
            else:
                start_compiled = re.compile(delimiter_str)
            end_val = multiline_end_delimiters.get(delimiter_str, delimiter_str)
            if callable(end_val):
                compiled_end_map[start_compiled] = end_val
            elif multiline_delimiters_case_insensitive:
                compiled_end_map[start_compiled] = re.compile(f'(?i:{end_val})')
            else:
                compiled_end_map[start_compiled] = re.compile(end_val)
            compiled_state_token_map[start_compiled] = _state_token_map_str.get(delimiter_str, TOKEN_STRING)
            compiled_delimiters.append(start_compiled)

        tokenizer = SyntaxHighlighter(
            name=name,
            plain_pattern=plain_pattern,
            plain_group_to_token=group_to_token,
            multiline_delimiters=tuple(compiled_delimiters),
            multiline_end_map=compiled_end_map,
            line_comment_prefixes=line_comment_prefixes,
            simple_string_pattern=re.compile(simple_string_pattern) if simple_string_pattern else None,
            state_token_map=compiled_state_token_map,
            delimiter_escape_char=delimiter_escape_char,
            token_color_map=token_color_map or {},
        )

        SyntaxHighlighter._plugins_by_name[name.casefold()] = tokenizer
        SyntaxHighlighter._extensions_by_name[name.casefold()] = extensions
        for extension in extensions:
            SyntaxHighlighter._plugins_by_extension[str(extension).casefold()] = tokenizer
        for filename in filenames:
            SyntaxHighlighter._plugins_by_filename[str(filename).casefold()] = tokenizer
        return tokenizer

    @staticmethod
    def _lookup_plugin(lookup_key: str):
        return SyntaxHighlighter._plugins_by_extension.get(lookup_key) or \
            SyntaxHighlighter._plugins_by_filename.get(lookup_key) or \
            SyntaxHighlighter._plugins_by_name.get(lookup_key)


    @staticmethod
    def get_plugin(language_key: str):
        """
        Get a registered SyntaxHighlighter plugin by language name or file extension.

        Parameters:
        language_key (str):
            The language name or file extension to look up.

        Returns:
            SyntaxHighlighter instance if found, else None.
        """
        if not language_key:
            return None
        lookup_key = str(language_key).casefold()
        plugin = SyntaxHighlighter._lookup_plugin(lookup_key)
        if plugin is not None:
            return plugin
        name = _HL_NAME_BY_KEY.get(lookup_key)
        if name is not None:
            factory = _SYNTAXHIGHLIGHTERS.get(name.casefold())
            if factory is not None:
                return factory()
        return None

    @staticmethod
    def get_available_plugins() -> dict:
        """
        get the available highlighter names and their extensions.

        Returns:
        (dict):
            a sorted dict mapping names -> extensions
        """
        return dict(sorted(_HL_EXT_BY_NAME.items()))

    @staticmethod
    def _build_plain_regex_and_tokens(
            lex_keywords: tuple = (),
            lex_keywords_case_insensitive: bool = False,
            lex_builtins: tuple = (),
            lex_builtins_case_insensitive: bool = False,
            number_pattern: str = None,
            extra_plain_patterns: tuple = (),
            extra_group_to_token: dict = None
    ) -> tuple:
        parts = []
        group_to_token = {
            TOKEN_KEYWORD: TOKEN_KEYWORD,
            TOKEN_BUILTIN: TOKEN_BUILTIN,
            TOKEN_NUMBER: TOKEN_NUMBER,
        }

        if lex_keywords:
            word_pattern = '|'.join(sorted(lex_keywords, key=lambda x: (-len(x), x)))
            i = 'i' * lex_keywords_case_insensitive
            parts.append(fr"(?P<keyword>\b(?{i}:" + word_pattern + r")\b)")

        if lex_builtins:
            word_pattern = '|'.join(sorted(lex_builtins, key=lambda x: (-len(x), x)))
            i = 'i' * lex_builtins_case_insensitive
            parts.append(fr"(?P<builtin>\b(?{i}:" + word_pattern + r")\b(?=\s*\())")

        if number_pattern:
            parts.append(r"(?P<number>(?x:" + number_pattern + r"))")

        for extra_pattern in extra_plain_patterns:
            if extra_pattern:
                parts.append(extra_pattern)

        if extra_group_to_token:
            group_to_token.update(extra_group_to_token)

        if not parts:
            return None, group_to_token
        return re.compile('|'.join(parts)), group_to_token

    @staticmethod
    def _normalize_tokens(tokens: list) -> list:
        """
        guarantees the ascending, non-overlapping order
        when a single match emits several groups.
        """
        if len(tokens) < 2:
            return tokens
        # O(n) check to skip sorting, most calls are sorted already
        for prev, token in zip(tokens, tokens[1:]):
            if token[0] <= prev[0] or token[0] < prev[1]:
                break
        else:
            return tokens
        tokens.sort(key=lambda token: (token[0], -token[1]))
        normalized = []
        last_end = -1
        for token in tokens:
            if token[0] < last_end:
                continue
            normalized.append(token)
            last_end = token[1]
        return normalized

    def tokenize_line(self, line: str, state=None) -> tuple:
        """
        Tokenize a single line of code.

        Parameters:
        line (str):
            The line of code to tokenize.
        state (Any, optional):
            The current state for multi-line tokenization.

        Returns:
        (tuple):
            A tuple containing the list of tokens and the updated state.
        """
        tokens = []
        idx = 0
        active_state = state

        multiline_delimiters = self.multiline_delimiters
        multiline_end_map = self.multiline_end_map
        state_token_map = self.state_token_map
        line_comment_prefixes = self.line_comment_prefixes
        plain_pattern = self.plain_pattern
        plain_group_to_token = self.plain_group_to_token
        simple_string_pattern = self.simple_string_pattern
        delimiter_escape_char = self.delimiter_escape_char

        if not line and active_state is not None:
            return tokens, active_state

        while idx < len(line):
            if active_state is not None:
                start_pattern, end_pattern = active_state
                end_m = end_pattern.search(line, idx)
                state_token = state_token_map.get(start_pattern, TOKEN_STRING)
                if end_m is None:
                    tokens.append((idx, len(line), state_token))
                    return self._normalize_tokens(tokens), active_state
                tokens.append((idx, end_m.end(), state_token))
                idx = end_m.end()
                active_state = None
                continue

            next_special = len(line)
            next_type = None
            next_value = None

            for start_pattern in multiline_delimiters:
                m = start_pattern.search(line, idx)
                if m is not None and m.start() < next_special:
                    if delimiter_escape_char and m.start() > 0 and line[m.start() - 1] == delimiter_escape_char:
                        continue
                    next_special = m.start()
                    next_type = TYPE_DELIMITER
                    next_value = (start_pattern, m)

            for comment_prefix in line_comment_prefixes:
                comment_idx = line.find(comment_prefix, idx)
                if 0 <= comment_idx < next_special:
                    next_special = comment_idx
                    next_type = TYPE_COMMENT
                    next_value = comment_prefix

            simple_string_match = None
            if simple_string_pattern is not None:
                simple_string_match = simple_string_pattern.search(line, idx)
                if simple_string_match is not None and simple_string_match.start() < next_special:
                    next_special = simple_string_match.start()
                    next_type = TYPE_SIMPLE_STRING
                    next_value = simple_string_match

            if next_special > idx:
                plain_segment = line[idx:next_special]
                if plain_pattern is not None and plain_segment:
                    for match in plain_pattern.finditer(plain_segment):
                        # a pattern may expose several named groups at once
                        for match_group, match_value in match.groupdict().items():
                            if match_value is None:
                                continue
                            token_type = plain_group_to_token.get(match_group)
                            if token_type is None:
                                continue
                            start, end = match.span(match_group)
                            if start == end:
                                continue
                            tokens.append((idx + start, idx + end, token_type))
                idx = next_special

            if idx >= len(line):
                break

            if next_type == TYPE_COMMENT:
                tokens.append((idx, len(line), TOKEN_COMMENT))
                return self._normalize_tokens(tokens), None

            if next_type == TYPE_DELIMITER:
                start_pattern, start_match = next_value
                end_val = multiline_end_map.get(start_pattern, start_pattern)
                if callable(end_val):
                    end_pattern = re.compile(end_val(start_match))
                else:
                    end_pattern = end_val
                state_token = state_token_map.get(start_pattern, TOKEN_STRING)
                end_m = end_pattern.search(line, start_match.end())
                if end_m is None:
                    tokens.append((start_match.start(), len(line), state_token))
                    return self._normalize_tokens(tokens), (start_pattern, end_pattern)
                tokens.append((start_match.start(), end_m.end(), state_token))
                idx = end_m.end()
                continue

            if next_type == TYPE_SIMPLE_STRING and next_value is not None:
                tokens.append((next_value.start(), next_value.end(), TOKEN_STRING))
                idx = next_value.end()
                continue

            idx += 1

        return self._normalize_tokens(tokens), None


def _wrapper_factory(action_map):
    def register(name: str, *extensions: str, filenames: tuple = ()):
        def _register_action(func):
            def _build():
                return SyntaxHighlighter.register(name, extensions, filenames, **func())
            action_map[name.casefold()] = _build
            _HL_NAME_BY_KEY[name.casefold()] = name
            for key in (*extensions, *filenames):
                _HL_NAME_BY_KEY[str(key).casefold()] = name
            _HL_EXT_BY_NAME[name.casefold()] = extensions
            return func
        return _register_action
    return register


register_syntaxhighlighter = _wrapper_factory(_SYNTAXHIGHLIGHTERS)


@register_syntaxhighlighter('python', '.py', '.pyw', '.pyi')
def _python_highlighter():
    return dict(
        lex_keywords=tuple(set(keyword.kwlist) - {'def', 'lambda', 'class'}),
        extra_plain_patterns=(
            r"(?P<decl_keyword>\b(?:def|lambda|class)\b)",
            r"(?P<symbols>[\[\]\{\}\(\)\+\-\*\/\=\%\<\>\&\|\^\~\.\@])",
        ),
        extra_group_to_token={
            'decl_keyword': 'decl_keyword',
            'symbols': 'symbols',
        },
        lex_builtins=tuple((f for f in dir(builtins) if not f.startswith('_'))),
        number_pattern=r"""
    (?<![0-9A-Za-z_.$])
    (?:
        0[bB][01](?:_?[01])* |
        0[oO][0-7](?:_?[0-7])* |
        0[xX][0-9a-fA-F](?:_?[0-9a-fA-F])* |
        [1-9](?:_?\d)*(?:\.\d(?:_?\d)*)?(?:[eE][+-]?\d(?:_?\d)*)? |
        \.\d(?:_?\d)*(?:[eE][+-]?\d(?:_?\d)*)? | 0 |
        (?:
            (?:[1-9](?:_?\d)*(?:\.\d(?:_?\d)*)?(?:[eE][+-]?\d(?:_?\d)*)?)?
            [+-]?
            \d(?:_?\d)*(?:\.\d(?:_?\d)*)?(?:[eE][+-]?\d(?:_?\d)*)?
            [jJ]
        )
    )
    (?![0-9A-Za-z_.$])
    """,
        simple_string_pattern=r"(['\"])(?:\\.|(?!\1)[^\\\n])*\1",
        line_comment_prefixes=('#',),
        multiline_delimiters=(r'"""', r"'''"),
        state_token_map={
            r'"""': TOKEN_STRING,
            r"'''": TOKEN_STRING,
        },
        token_color_map={
            'decl_keyword': 'magenta',
            'symbols': 'yellow',
        }
    )


@register_syntaxhighlighter('java', '.java')
def _java_highlighter():
    return dict(
        lex_keywords=(
            'assert', 'break', 'case', 'catch',
            'const', 'continue', 'default', 'do', 'else', 'enum',
            'finally', 'for', 'goto', 'if',
            'instanceof', 'native', 'new',
            'return',
            'strictfp', 'super', 'switch', 'synchronized', 'this', 'throw', 'throws',
            'transient', 'try', 'volatile',
            'while', 'true', 'false', 'null',
            'var', 'record', 'sealed', 'permits', 'non-sealed',
        ),
        lex_builtins=(
            'toString', 'equals', 'hashCode', 'getClass', 'clone', 'wait', 'notify', 'notifyAll',
            'currentTimeMillis', 'nanoTime', 'exit', 'gc', 'getProperty', 'getenv', 'arraycopy',
            'lineSeparator',
            'abs', 'max', 'min', 'sqrt', 'pow', 'round', 'ceil', 'floor', 'random', 'sin', 'cos',
            'tan', 'log', 'log10', 'exp',
            'length', 'isEmpty', 'charAt', 'substring', 'indexOf', 'lastIndexOf', 'contains',
            'equalsIgnoreCase', 'toUpperCase', 'toLowerCase', 'trim', 'replace', 'replaceAll',
            'split', 'startsWith', 'endsWith', 'valueOf', 'format',
            'parseInt', 'parseDouble', 'parseLong', 'compareTo',
            'print', 'println', 'printf',
        ),
        extra_plain_patterns=(
            r"(?P<import_keyword>\b(?:import|package)\b)",
            r"(?P<object_keyword>\b(?:boolean|double|float|char|long|int|short|byte|void|public|private|protected|final|static|abstract|class|extends|implements|interface)\b)",
            r"(?P<symbols>[\[\]\{\}\(\)\+\-\*\/\=\%\<\>\&\|\^\~\.\@])",
        ),
        extra_group_to_token={
            'import_keyword': 'import_keyword',
            'object_keyword': 'object_keyword',
            'symbols': 'symbols',
        },
        number_pattern=r"""
    (?<![0-9A-Za-z_.$])
    (?:
        0[bB][01](?:_?[01])*[lL]? |
        0[xX][0-9a-fA-F](?:_?[0-9a-fA-F])*[lL]? |
        \d(?:_?\d)*(?:\.\d(?:_?\d)*)?(?:[eE][+-]?\d(?:_?\d)*)?[fFdDlL]? |
        \.\d(?:_?\d)*(?:[eE][+-]?\d(?:_?\d)*)?[fFdD]?
    )
    (?![0-9A-Za-z_.$])
    """,
        simple_string_pattern=r"(['\"])(?:\\.|(?!\1)[^\\\n])*\1",
        line_comment_prefixes=('//',),
        multiline_delimiters=(r'/\*', r'"""'),
        multiline_end_delimiters={
            r'/\*': r'\*/',
        },
        state_token_map={
            r'/\*': TOKEN_COMMENT,
            r'"""': TOKEN_STRING,
        },
        token_color_map={
            'import_keyword': 'red',
            'object_keyword': 'magenta',
            'symbols': 'yellow',
        }
    )


@register_syntaxhighlighter('autoit', '.au3')
def _autoit_highlighter():
    return dict(
        lex_keywords=(
            'False', 'True', 'ContinueCase', 'ContinueLoop', 'Default', 'Dim', 'Global',
            'Local', 'Const', 'Do', 'Until', 'Enum', 'Exit', 'ExitLoop', 'For', 'To',
            'Step', 'Next', 'In', 'Func', 'Return', 'EndFunc', 'If', 'Then', 'ElseIf', 'Else',
            'EndIf', 'Null', 'ReDim', 'Select', 'Case', 'EndSelect', 'Static', 'Switch', 'EndSwitch',
            'Volatile', 'While', 'WEnd', 'With', 'EndWith', 'ByRef', 'And', 'Or', 'Not',
        ),
        lex_keywords_case_insensitive=True,
        lex_builtins=(
            'Function', 'Abs', 'ACos', 'AdlibRegister', 'AdlibUnRegister', 'Asc', 'AscW', 'ASin', 'Assign',
            'ATan', 'AutoItSetOption', 'AutoItWinGetTitle', 'AutoItWinSetTitle', 'Beep', 'Binary', 'BinaryLen',
            'BinaryMid', 'BinaryToString', 'BitAND', 'BitNOT', 'BitOR', 'BitRotate', 'BitShift', 'BitXOR', 'BlockInput',
            'Break', 'Call', 'CDTray', 'Ceiling', 'Chr', 'ChrW', 'ClipGet', 'ClipPut', 'ConsoleRead', 'ConsoleWrite',
            'ConsoleWriteError', 'ControlClick', 'ControlCommand', 'ControlDisable', 'ControlEnable', 'ControlFocus',
            'ControlGetFocus', 'ControlGetHandle', 'ControlGetPos', 'ControlGetText', 'ControlHide', 'ControlListView',
            'ControlMove', 'ControlSend', 'ControlSetText', 'ControlShow', 'ControlTreeView', 'Cos', 'Dec', 'DirCopy',
            'DirCreate', 'DirGetSize', 'DirMove', 'DirRemove', 'DllCall', 'DllCallAddress', 'DllCallbackFree', 'DllCallbackGetPtr',
            'DllCallbackRegister', 'DllClose', 'DllOpen', 'DllStructCreate', 'DllStructGetData', 'DllStructGetPtr', 'DllStructGetSize',
            'DllStructSetData', 'DriveGetDrive', 'DriveGetFileSystem', 'DriveGetLabel', 'DriveGetSerial', 'DriveGetType',
            'DriveMapAdd', 'DriveMapDel', 'DriveMapGet', 'DriveSetLabel', 'DriveSpaceFree', 'DriveSpaceTotal', 'DriveStatus',
            'EnvGet', 'EnvSet', 'EnvUpdate', 'Eval', 'Execute', 'Exp', 'FileChangeDir', 'FileClose', 'FileCopy', 'FileCreateNTFSLink',
            'FileCreateShortcut', 'FileDelete', 'FileExists', 'FileFindFirstFile', 'FileFindNextFile', 'FileFlush', 'FileGetAttrib',
            'FileGetEncoding', 'FileGetLongName', 'FileGetPos', 'FileGetShortcut', 'FileGetShortName', 'FileGetSize', 'FileGetTime',
            'FileGetVersion', 'FileInstall', 'FileMove', 'FileOpen', 'FileOpenDialog', 'FileRead', 'FileReadLine', 'FileReadToArray',
            'FileRecycle', 'FileRecycleEmpty', 'FileSaveDialog', 'FileSelectFolder', 'FileSetAttrib', 'FileSetEnd', 'FileSetPos',
            'FileSetTime', 'FileWrite', 'FileWriteLine', 'Floor', 'FtpSetProxy', 'FuncName', 'GUICreate', 'GUICtrlCreateAvi',
            'GUICtrlCreateButton', 'GUICtrlCreateCheckbox', 'GUICtrlCreateCombo', 'GUICtrlCreateContextMenu', 'GUICtrlCreateDate',
            'GUICtrlCreateDummy', 'GUICtrlCreateEdit', 'GUICtrlCreateGraphic', 'GUICtrlCreateGroup', 'GUICtrlCreateIcon', 'GUICtrlCreateInput',
            'GUICtrlCreateLabel', 'GUICtrlCreateList', 'GUICtrlCreateListView', 'GUICtrlCreateListViewItem', 'GUICtrlCreateMenu',
            'GUICtrlCreateMenuItem', 'GUICtrlCreateMonthCal', 'GUICtrlCreateObj', 'GUICtrlCreatePic', 'GUICtrlCreateProgress',
            'GUICtrlCreateRadio', 'GUICtrlCreateSlider', 'GUICtrlCreateTab', 'GUICtrlCreateTabItem', 'GUICtrlCreateTreeView',
            'GUICtrlCreateTreeViewItem', 'GUICtrlCreateUpdown', 'GUICtrlDelete', 'GUICtrlGetHandle', 'GUICtrlGetState', 'GUICtrlRead',
            'GUICtrlRecvMsg', 'GUICtrlRegisterListViewSort', 'GUICtrlSendMsg', 'GUICtrlSendToDummy', 'GUICtrlSetBkColor', 'GUICtrlSetColor',
            'GUICtrlSetCursor', 'GUICtrlSetData', 'GUICtrlSetDefBkColor', 'GUICtrlSetDefColor', 'GUICtrlSetFont', 'GUICtrlSetGraphic',
            'GUICtrlSetImage', 'GUICtrlSetLimit', 'GUICtrlSetOnEvent', 'GUICtrlSetPos', 'GUICtrlSetResizing', 'GUICtrlSetState',
            'GUICtrlSetStyle', 'GUICtrlSetTip', 'GUIDelete', 'GUIGetCursorInfo', 'GUIGetMsg', 'GUIGetStyle', 'GUIRegisterMsg',
            'GUISetAccelerators', 'GUISetBkColor', 'GUISetCoord', 'GUISetCursor', 'GUISetFont', 'GUISetHelp', 'GUISetIcon', 'GUISetOnEvent',
            'GUISetState', 'GUISetStyle', 'GUIStartGroup', 'GUISwitch', 'Hex', 'HotKeySet', 'HttpSetProxy', 'HttpSetUserAgent', 'HWnd',
            'InetClose', 'InetGet', 'InetGetInfo', 'InetGetSize', 'InetRead', 'IniDelete', 'IniRead', 'IniReadSection',
            'IniReadSectionNames', 'IniRenameSection', 'IniWrite', 'IniWriteSection', 'InputBox', 'Int', 'IsAdmin', 'IsArray', 'IsBinary',
            'IsBool', 'IsDeclared', 'IsDllStruct', 'IsFloat', 'IsFunc', 'IsHWnd', 'IsInt', 'IsKeyword', 'IsMap', 'IsNumber', 'IsObj',
            'IsPtr', 'IsString', 'Log', 'MapAppend', 'MapExists', 'MapKeys', 'MapRemove', 'MemGetStats', 'Mod', 'MouseClick', 'MouseClickDrag',
            'MouseDown', 'MouseGetCursor', 'MouseGetPos', 'MouseMove', 'MouseUp', 'MouseWheel', 'MsgBox', 'Number', 'ObjCreate',
            'ObjCreateInterface', 'ObjEvent', 'ObjGet', 'ObjName', 'OnAutoItExitRegister', 'OnAutoItExitUnRegister', 'Ping', 'PixelChecksum',
            'PixelGetColor', 'PixelSearch', 'ProcessClose', 'ProcessExists', 'ProcessGetStats', 'ProcessList', 'ProcessSetPriority', 'ProcessWait',
            'ProcessWaitClose', 'ProgressOff', 'ProgressOn', 'ProgressSet', 'Ptr', 'Random', 'RegDelete', 'RegEnumKey', 'RegEnumVal', 'RegRead',
            'RegWrite', 'Round', 'Run', 'RunAs', 'RunAsWait', 'RunWait', 'Send', 'SendKeepActive', 'SetError', 'SetExtended', 'ShellExecute',
            'ShellExecuteWait', 'Shutdown', 'Sin', 'Sleep', 'SoundPlay', 'SoundSetWaveVolume', 'SplashImageOn', 'SplashOff', 'SplashTextOn', 'Sqrt',
            'SRandom', 'StatusbarGetText', 'StderrRead', 'StdinWrite', 'StdioClose', 'StdoutRead', 'String', 'StringAddCR', 'StringCompare', 'StringFormat',
            'StringFromASCIIArray', 'StringInStr', 'StringIsAlNum', 'StringIsAlpha', 'StringIsASCII', 'StringIsDigit', 'StringIsFloat', 'StringIsInt',
            'StringIsLower', 'StringIsSpace', 'StringIsUpper', 'StringIsXDigit', 'StringLeft', 'StringLen', 'StringLower', 'StringMid', 'StringRegExp',
            'StringRegExpReplace', 'StringReplace', 'StringReverse', 'StringRight', 'StringSplit', 'StringStripCR', 'StringStripWS', 'StringToASCIIArray',
            'StringToBinary', 'StringTrimLeft', 'StringTrimRight', 'StringUpper', 'Tan', 'TCPAccept', 'TCPCloseSocket', 'TCPConnect', 'TCPListen',
            'TCPNameToIP', 'TCPRecv', 'TCPSend', 'TCPShutdown', 'TCPStartup', 'TimerDiff', 'TimerInit', 'ToolTip', 'TrayCreateItem', 'TrayCreateMenu',
            'TrayGetMsg', 'TrayItemDelete', 'TrayItemGetHandle', 'TrayItemGetState', 'TrayItemGetText', 'TrayItemSetOnEvent', 'TrayItemSetState',
            'TrayItemSetText', 'TraySetClick', 'TraySetIcon', 'TraySetOnEvent', 'TraySetPauseIcon', 'TraySetState', 'TraySetToolTip', 'TrayTip',
            'UBound', 'UDPBind', 'UDPCloseSocket', 'UDPOpen', 'UDPRecv', 'UDPSend', 'VarGetType', 'WinActivate', 'WinActive', 'WinClose', 'WinExists',
            'WinFlash', 'WinGetCaretPos', 'WinGetClassList', 'WinGetClientSize', 'WinGetHandle', 'WinGetPos', 'WinGetProcess', 'WinGetState',
            'WinGetText', 'WinGetTitle', 'WinKill', 'WinList', 'WinMenuSelectItem', 'WinMinimizeAll', 'WinMinimizeAllUndo', 'WinMove',
            'WinSetOnTop', 'WinSetState', 'WinSetTitle', 'WinSetTrans', 'WinWait', 'WinWaitActive', 'WinWaitClose', 'WinWaitNotActive',
        ),
        lex_builtins_case_insensitive=True,
        extra_plain_patterns=(
            r"(?P<hashtag_keywords>(?i:#(?:include-once|include|NoTrayIcon|OnAutoItStartRegister|pragma|RequireAdmin))\b)",
            r"(?P<preproccesing>(?i:#(?:Region|EndRegion|AutoIt3Wrapper.*))\b)",
            r"(?P<at_keywords>(?i:@(?:AppDataCommonDir|AppDataDir|AutoItExe|AutoItPID|AutoItVersion|AutoItX64|COM_EventObj|CommonFilesDir|Compiled|ComputerName|ComSpec|primary|CPUArch|CR|CRLF|DesktopCommonDir|DesktopDepth|DesktopDir|DesktopHeight|DesktopRefresh|DesktopWidth|DocumentsCommonDir|error|exitCode|exitMethod|extended|FavoritesCommonDir|FavoritesDir|GUI_CtrlHandle|GUI_CtrlId|GUI_DragFile|GUI_DragId|GUI_DropId|GUI_WinHandle|HomeDrive|HomePath|HomeShare|HotKeyPressed|HOUR|IPAddress1|IPAddress2|IPAddress3|IPAddress4|KBLayout|LF|LocalAppDataDir|LogonDNSDomain|LogonDomain|LogonServer|MDAY|MIN|MON|MSEC|MUILang|MyDocumentsDir|NumParams|OSArch|OSBuild|OSLang|OSServicePack|OSType|OSVersion|ProgramFilesDir|ProgramsCommonDir|ProgramsDir|ScriptDir|ScriptFullPath|ScriptLineNumber|ScriptName|SEC|StartMenuCommonDir|StartMenuDir|StartupCommonDir|StartupDir|SW_DISABLE|SW_ENABLE|SW_HIDE|SW_LOCK|SW_MAXIMIZE|SW_MINIMIZE|SW_RESTORE|SW_SHOW|SW_SHOWDEFAULT|SW_SHOWMAXIMIZED|SW_SHOWMINIMIZED|SW_SHOWMINNOACTIVE|SW_SHOWNA|SW_SHOWNOACTIVATE|SW_SHOWNORMAL|SW_UNLOCK|SystemDir|TAB|TempDir|TRAY_ID|TrayIconFlashing|TrayIconVisible|UserName|UserProfileDir|WDAY|WindowsDir|WorkingDir|YDAY|YEAR))\b)",
            r"(?P<variable>(?i:\$\w+)\b)",
            r"(?P<symbols>[\[\]\{\}\(\)\+\-\*\/\=\<\>\&\|\^\?\:])",
        ),
        extra_group_to_token={
            'hashtag_keywords': 'hashtag_keywords',
            'preproccesing': 'preproccesing',
            'at_keywords': 'at_keywords',
            'variable': 'variable',
            'symbols': 'symbols',
        },
        number_pattern=r"""
    (?<![0-9A-Za-z_.$])
    (?:
        0[xX][0-9a-fA-F]* |
        \d+(?:\.\d*)?(?:[eE][+-]?\d*)? |
        \.\d+(?:[eE][+-]?\d*)?
    )
    (?![0-9A-Za-z_.$])
    """,
        simple_string_pattern=r"(['\"])(?:\\.|(?!\1)[^\\\n])*\1",
        line_comment_prefixes=(';',),
        multiline_delimiters=(r'#comments-start', r'#cs'),
        multiline_end_delimiters={
            r'#comments-start': r'#comments-end',
            r'#cs': r'#ce',
        },
        multiline_delimiters_case_insensitive=True,
        state_token_map={
            r'#comments-start' : TOKEN_COMMENT,
            r'#cs': TOKEN_COMMENT,
        },
        token_color_map={
            TOKEN_KEYWORD: 'lightblue',
            TOKEN_BUILTIN: 'blue',
            TOKEN_NUMBER: 'lightblue',
            TOKEN_COMMENT: 'green',
            TOKEN_STRING: 'red',
            'hashtag_keywords': 'yellow',
            'preproccesing': 'red',
            'at_keywords': 'yellow',
            'variable': 'lightblack',
            'symbols': 'yellow',
        }
    )


@register_syntaxhighlighter('c/c++', '.c', '.h', '.cpp', '.cxx', '.cc', '.hpp', '.hxx', '.hh', '.h++', '.c++')
def _c_cpp_highlighter():
    return dict(
        lex_keywords=(
            'auto', 'break', 'case', 'continue', 'default', 'do',
            'else', 'for', 'goto', 'if',
            'return', 'sizeof', 'switch',
            'while', 'asm', 'typeof', 'inline', 'false', 'true',
            'co_await', 'co_return', 'co_yield', 'try', 'throw', 'this',
            'static_cast', 'reinterpret_cast', 'nullptr', 'new', 'noexcept',
            'dynamic_cast', 'catch',  'const_cast', 'delete',
            'operator', 'static_assert', 'typeid', 'typename', 'alignas', 'alignof', 'decltype',
            'and', 'and_eq', 'atomic_cancel', 'atomic_commit', 'atomic_noexcept', 'bitand',
            'bitor', 'compl', 'contract_assert', 'not', 'not_eq', 'or', 'or_eq', 'reflexpr',
            'synchronized', 'typename', 'xor', 'xor_eq',

        ),
        lex_builtins=(
            'printf', 'scanf', 'fprintf', 'fscanf', 'sprintf', 'sscanf', 'snprintf',
            'fopen', 'fclose', 'fread', 'fwrite', 'fseek', 'ftell', 'rewind',
            'fgets', 'fputs', 'fputc', 'fgetc', 'getchar', 'putchar', 'puts', 'gets',
            'malloc', 'calloc', 'realloc', 'free',
            'exit', 'abort', 'atexit',
            'strlen', 'strcpy', 'strncpy', 'strcat', 'strncat', 'strcmp', 'strncmp',
            'strchr', 'strrchr', 'strstr', 'strtok',
            'memset', 'memcpy', 'memmove', 'memcmp', 'memchr',
            'atoi', 'atof', 'atol', 'strtol', 'strtod', 'strtoul',
            'rand', 'srand', 'abs', 'labs', 'div', 'ldiv',
            'ceil', 'floor', 'sqrt', 'pow', 'fabs', 'sin', 'cos', 'tan',
            'asin', 'acos', 'atan', 'atan2', 'exp', 'log', 'log10',
            'assert', 'perror',
            'isalpha', 'isdigit', 'isalnum', 'isspace', 'isupper', 'islower',
            'toupper', 'tolower',
            'qsort', 'bsearch', 'NULL',
        ),
        extra_plain_patterns=(
            r"(?P<type_keyword>\b(?:unsigned|double|signed|float|short|void|char|long|int|bool|friend|mutable|explicit|volatile|namespace|public|protected|private|union|const|enum|virtual|template|extern|static|register|restrict|class|final|override|thread_local|consteval|constexpr|wchar_t)\b)",
            r"(?P<red_keyword>\b(?:concept|requires|constinit|using|export|import|module)\b)",
            r"(?P<preprocessor>#(?:include|define|defined|undef|ifdef|ifndef|elifdef|elifndef|elif|endif|pragma|error|warning|line|embed|if|else)\b)",
            r"(?P<typedef>\b(?:typedef|struct)\b)",
            r"(?P<charclass>\b(?:char8_t|char16_t|char32_t)\b)",
            r"(?P<symbols>[\[\]\{\}\(\)\+\-\*\/\=\%\<\>\&\|\^\~\.\!\?\:\,\;])",
        ),
        extra_group_to_token={
            'type_keyword': 'type_keyword',
            'red_keyword': 'red_keyword',
            'preprocessor': 'preprocessor',
            'symbols': 'symbols',
            'typedef': 'typedef',
            'charclass': 'charclass',
        },
        number_pattern=r"""
    (?<![0-9A-Za-z_.$])
    (?:
        0[bB][01](?:_?[01])*(?:[uU](?:ll?|LL?)?|(?:ll?|LL?)[uU]?)? |
        0[xX][0-9a-fA-F](?:_?[0-9a-fA-F])*(?:[uU](?:ll?|LL?)?|(?:ll?|LL?)[uU]?)? |
        0[0-7]+(?:[uU](?:ll?|LL?)?|(?:ll?|LL?)[uU]?)? |
        \d(?:_?\d)*(?:\.\d(?:_?\d)*)?(?:[eE][+-]?\d(?:_?\d)*)?(?:[uU](?:ll?|LL?)?|(?:ll?|LL?)[uU]?|[fFlL])? |
        \.\d(?:_?\d)*(?:[eE][+-]?\d(?:_?\d)*)?[fFlL]?
    )
    (?![0-9A-Za-z_.$])
    """,
        simple_string_pattern=r"(['\"])(?:\\.|(?!\1)[^\\\n])*\1",
        line_comment_prefixes=('//',),
        multiline_delimiters=(r'/\*',),
        multiline_end_delimiters={r'/\*': r'\*/'},
        state_token_map={r'/\*': TOKEN_COMMENT},
        token_color_map={
            TOKEN_KEYWORD: 'lightblue',
            'type_keyword': 'magenta',
            'red_keyword': 'lightred',
            'preprocessor': 'cyan',
            'symbols': 'yellow',
            'typedef': 'red',
            'charclass': 'yellow',
        }
    )


@register_syntaxhighlighter('lua', '.lua')
def _lua_highlighter():
    return dict(
        lex_keywords=(
            'and', 'break', 'do', 'else', 'elseif',
            'end', 'false', 'for', 'function', 'global',
            'goto', 'if',
            'in', 'local', 'nil', 'not', 'or',
            'repeat', 'return', 'then', 'true', 'until', 'while',
        ),
        lex_builtins=(
            'dofile', 'dostring', 'next', 'nextvar', 'tostring',
            'print', 'tonumber', 'type', 'assert', 'error', 'setglobal',
            'getglobal', 'setfallback',
        ),
        extra_plain_patterns=(
            r"(?P<const>\<const\>)",
            r"(?P<symbols>[\[\]\{\}\(\)\+\-\*\/\=\%\<\>\^\.\:\,\;\#\~\&\|])",
        ),
        extra_group_to_token={
            'symbols': 'symbols',
            'const': 'const',
        },
        number_pattern=r"""
    (?<![0-9A-Za-z_.$])
    (?:
        0[xX][0-9a-fA-F]+ |
        \d+(?:\.\d*)?(?:[eE][+-]?\d+)? |
        \.\d+(?:[eE][+-]?\d+)?
    )
    (?![0-9A-Za-z_.$])
    """,
        simple_string_pattern=r"(['\"])(?:\\.|(?!\1)[^\\\n])*\1",
        line_comment_prefixes=('--',),
        multiline_delimiters=(r'--\[(=*)\[',),
        multiline_end_delimiters={r'--\[(=*)\[': lambda m: r'\]' + re.escape(m.group(1)) + r'\]'},
        state_token_map={r'--\[(=*)\[': TOKEN_COMMENT},
        token_color_map={
            TOKEN_KEYWORD: 'lightblue',
            'symbols': 'yellow',
            'const': 'lightmagenta',
        }
    )


@register_syntaxhighlighter('rust', '.rs')
def _rust_highlighter():
    return dict(
        lex_keywords=(
            'as', 'await', 'break', 'continue',
            'else', 'extern', 'false', 'for', 'if', 'in',
            'loop', 'match', 'mod', 'move',
            'return', 'self', 'Self', 'static', 'super',
            'true', 'type', 'union', 'while',
            'abstract', 'do', 'macro',
            'try', 'yield', 'raw',
            'macro_rules',
        ),
        lex_builtins=(
            'drop', 'Some', 'None', 'Ok', 'Err',
            'Box', 'Vec', 'String', 'Option', 'Result',
            'panic', 'assert', 'assert_eq', 'assert_ne',
            'println', 'print', 'eprintln', 'eprint',
            'format', 'write', 'writeln',
            'todo', 'unimplemented', 'unreachable',
            'clone', 'copy', 'default',
            'len', 'push', 'pop', 'contains', 'iter', 'map', 'filter',
            'unwrap', 'expect', 'into', 'from', 'into_iter',
            'min', 'max', 'abs', 'pow', 'sqrt',
        ),
        extra_plain_patterns=(
            r"(?P<decl_keyword>\b(?:let|mut|struct|trait|enum|const)\b)",
            r"(?P<fn_keyword>\b(?:async|crate|safe|unsafe|use|pub|priv|impl|dyn|where|fn|ref|become|box|final|gen|override|typeof|unsized|virtual)\b)",
            r"(?P<type_keyword>\b(?:bool|char|str|i8|i16|i32|i64|i128|isize|u8|u16|u32|u64|u128|usize|f32|f64)\b)",
            r"(?P<char>'.')",
            r"(?P<lifetime>'[A-Za-z_][A-Za-z0-9_]*\b)",
            r"(?P<macro_call>\b[A-Za-z_][A-Za-z0-9_]*!)",
            r"(?P<symbols>[\[\]\{\}\(\)\+\-\*\/\=\%\<\>\&\|\^\~\.\!\?\:\,\;\@\#])",
            r"(?P<crateattr>(?<=\[)(?:\\.|[^\]\\\n])*(?=\]))",
        ),
        extra_group_to_token={
            'decl_keyword': 'decl_keyword',
            'fn_keyword': 'fn_keyword',
            'type_keyword': 'type_keyword',
            'char': 'char',
            'lifetime': 'lifetime',
            'macro_call': 'macro_call',
            'symbols': 'symbols',
            'crateattr': 'crateattr',
        },
        number_pattern=r"""
    (?<![0-9A-Za-z_.$])
    (?:
        0[bB][01][01_]*(?:_?(?:i8|i16|i32|i64|i128|isize|u8|u16|u32|u64|u128|usize))? |
        0[oO][0-7][0-7_]*(?:_?(?:i8|i16|i32|i64|i128|isize|u8|u16|u32|u64|u128|usize))? |
        0[xX][0-9a-fA-F][0-9a-fA-F_]*(?:_?(?:i8|i16|i32|i64|i128|isize|u8|u16|u32|u64|u128|usize))? |
        \d[\d_]*(?:\.[\d_]+)?(?:[eE][+-]?[\d_]+)?(?:_?(?:f32|f64|i8|i16|i32|i64|i128|isize|u8|u16|u32|u64|u128|usize))?
    )
    (?![0-9A-Za-z_.$])
    """,
        simple_string_pattern=r'"(?:\\.|[^"\\\n])*"',
        line_comment_prefixes=('//',),
        multiline_delimiters=(r'/\*',),
        multiline_end_delimiters={r'/\*': r'\*/'},
        state_token_map={r'/\*': TOKEN_COMMENT},
        delimiter_escape_char='',
        token_color_map={
            TOKEN_KEYWORD: 'lightblue',
            'decl_keyword': 'magenta',
            'fn_keyword': 'red',
            'type_keyword': 'yellow',
            'char': 'lightgreen',
            'lifetime': 'yellow',
            'macro_call': 'blue',
            'symbols': 'lightcyan',
            'crateattr': 'lightyellow',
        }
    )


@register_syntaxhighlighter('toml', '.toml')
def _toml_highlighter():
    return dict(
        lex_keywords=('true', 'false'),
        extra_plain_patterns=(
            r"(?P<section>\[\[?[A-Za-z0-9_.\-]+(?:\s*\.\s*[A-Za-z0-9_.\-]+)*\]\]?)",
            r"(?P<key>[A-Za-z0-9_.\-]+\s*=(?!=))",
        ),
        extra_group_to_token={
            'section': 'section',
            'key': 'key',
        },
        number_pattern=r"""
    (?<![0-9A-Za-z_.$])
    (?:
        \d{4}-\d{2}-\d{2}(?:[Tt ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})?)? |
        \d{2}:\d{2}:\d{2}(?:\.\d+)? |
        0[xX][0-9a-fA-F](?:_?[0-9a-fA-F])* |
        0[oO][0-7](?:_?[0-7])* |
        0[bB][01](?:_?[01])* |
        [+-]?(?:inf|nan) |
        [+-]?\d(?:_?\d)*(?:\.\d(?:_?\d)*)?(?:[eE][+-]?\d(?:_?\d)*)?
    )
    (?![0-9A-Za-z_.$])
    """,
        simple_string_pattern=r"(['\"])(?:\\.|(?!\1)[^\\\n])*\1",
        line_comment_prefixes=('#',),
        multiline_delimiters=(r"'''", r'"""'),
        state_token_map={
            r"'''": TOKEN_STRING,
            r'"""': TOKEN_STRING,
        },
        token_color_map={
            TOKEN_KEYWORD: 'lightred',
            TOKEN_NUMBER: 'red',
            'section': 'yellow',
            'key': 'lightyellow',
        }
    )

# TODO: !
@register_syntaxhighlighter('markdown', '.md', '.markdown', '.mdown', '.mkd', '.mkdn', '.mdx')
def _markdown_highlighter():
    return dict(
        extra_plain_patterns=(
            # atx headings (#, ##, ...)
            r"(?P<heading>^#{1,6}(?=\s|$)[^\n]*)",
            # setext headings, i.e. the ==== / ---- underline
            r"(?P<setext>^(?:=+|-{2,})\s*$)",
            # thematic breaks (***, ___, ---)
            r"(?P<thematic>^\s*(?:\*\s*){3,}$|^\s*(?:_\s*){3,}$|^\s*(?:-\s*){3,}$)",
            # ordered / unordered list markers
            r"(?P<list_marker>^\s*(?:[-*+]|\d{1,9}[.)])\s+)",
            # blockquotes
            r"(?P<blockquote>^\s*>+\s?)",
            # inline html comment
            r"(?P<html_comment_inline><!--.*?-->)",
            # html: the tag is not captured as a whole, instead every part that
            # carries meaning becomes its own token (like vs code does):
            # brackets, tag name, attribute names and attribute values.
            r"(?P<html_punct_open></|<(?=[A-Za-z!/]))",
            r"(?P<html_punct_close>(?<=[\w\"'/])/?>(?!\d))",
            # tag name, right after "<" or "</"
            r"(?P<html_tagname>(?<=<)/?[A-Za-z][A-Za-z0-9:-]*|(?<=</)[A-Za-z][A-Za-z0-9:-]*)",
            # url-bearing attributes get their own token
            r"(?P<html_attr_url>(?<=[\s\"'])(?:src|href|data|action|poster|cite|xlink:href)(?=\s*=\s*[\"']))",
            r"(?P<html_attr_name>(?<=[\s\"'])[A-Za-z_:][-A-Za-z0-9_:.]*(?=\s*=\s*[\"']))",
            r"(?P<html_attr_value>(?<==)[\"'][^\"'\n]*[\"'])",
            # html entities (&amp;, &#169;, ...)
            r"(?P<entity>&#?[A-Za-z0-9]+;)",
            # links and images. the alternatives are ordered from most to least
            # nested, and every group tiles a non-overlapping part of the match so
            # the tokenizer can color each piece (e.g. an image used as link text).
            # A: [![alt][ref]][ref]
            r"(?P<image_link_open>\[)(?P<image_link_image>!\[[^\[\]\n]*\])(?P<image_link_close>\])(?P<image_link_ref>\[[^\[\]\n]*\])",
            # B: [![alt](src)](href)
            r"(?P<image_link_open2>\[)(?P<image_link_image2>!\[[^\[\]\n]*\])(?P<image_link_src2>\([^()\n]*(?:\([^()\n]*\)[^()\n]*)*\))(?P<image_link_close2>\])(?P<image_link_href2>\([^()\n]*(?:\([^()\n]*\)[^()\n]*)*\))",
            # C: ![alt](src)
            r"(?P<image>!\[[^\[\]\n]*\])(?P<image_url>\([^()\n]*(?:\([^()\n]*\)[^()\n]*)*\))",
            # D: ![alt][ref]
            r"(?P<image2>!\[[^\[\]\n]*\])(?P<image_ref2>\[[^\[\]\n]*\])",
            # E: [text](href)
            r"(?P<link_label>\[[^\[\]\n]*\])(?P<link_url>\([^()\n]*(?:\([^()\n]*\)[^()\n]*)*\))",
            # F: [text][ref]
            r"(?P<link_label2>\[[^\[\]\n]*\])(?P<link_ref2>\[[^\[\]\n]*\])",
            # G: ![alt] shortcut image
            r"(?P<image3>!\[[^\[\]\n]*\])",
            # autolinks (<https://...>)
            r"(?P<autolink><[A-Za-z][A-Za-z0-9+.-]*:[^<>\s]+>)",
            # emphasis, guarded against escaped delimiters and intraword underscores
            r"(?P<bold>\*\*(?!\s)[^*\n]+?(?<![\s\\])\*\*|(?<![\w\\])__(?!\s)[^_\n]+?(?<![\s\\])__(?!\w))",
            r"(?P<italic>(?<![\\*\w])\*(?!\s)[^*\n]+?(?<![\s\\])\*(?!\*)|(?<![\w\\])_(?!\s)[^_\n]+?(?<![\s\\])_(?!\w))",
            r"(?P<strike>~~(?!\s)[^~\n]+?(?<![\s\\])~~)",
        ),
        extra_group_to_token={
            'heading': 'heading',
            'setext': 'heading',
            'thematic': 'thematic',
            'list_marker': 'list_marker',
            'blockquote': 'blockquote',
            'html_comment_inline': 'html_comment',
            'html_punct_open': 'html_punct',
            'html_punct_close': 'html_punct',
            'html_tagname': 'html_tagname',
            'html_attr_url': 'html_attr_url',
            'html_attr_name': 'html_attr_name',
            'html_attr_value': 'html_attr_value',
            'entity': 'entity',
            # images keep their own token, everything else that belongs to a link
            # (brackets, labels, urls, refs) shares the link token
            'image': 'image',
            'image2': 'image',
            'image3': 'image',
            'image_link_image': 'image',
            'image_link_image2': 'image',
            'image_url': 'link',
            'image_ref2': 'link',
            'image_link_src2': 'link',
            'image_link_href2': 'link',
            'image_link_open': 'link',
            'image_link_open2': 'link',
            'image_link_close': 'link',
            'image_link_close2': 'link',
            'image_link_ref': 'link',
            'link_label': 'link',
            'link_label2': 'link',
            'link_url': 'link',
            'link_ref2': 'link',
            'autolink': 'link',
            'bold': 'bold',
            'italic': 'italic',
            'strike': 'strike',
        },
        # inline code spans
        simple_string_pattern=r"`[^`\n]*`",
        # fenced code blocks (``` / ~~~) and multi-line html comments span lines
        multiline_delimiters=(r'```[^\n]*', r'~~~[^\n]*', r'<!--'),
        multiline_end_delimiters={
            r'```[^\n]*': lambda _m: r'```',
            r'~~~[^\n]*': lambda _m: r'~~~',
            r'<!--': r'-->',
        },
        state_token_map={
            r'```[^\n]*': 'codeblock',
            r'~~~[^\n]*': 'codeblock',
            r'<!--': 'html_comment',
        },
        delimiter_escape_char='',
        token_color_map={
            'heading': 'lightgreen',
            'thematic': 'lightblack',
            'list_marker': 'lightcyan',
            'blockquote': 'lightblack',
            'html_comment': 'lightblack',
            'html_punct': 'lightblack',
            'html_tagname': 'red',
            'html_attr_url': 'magenta',
            'html_attr_name': 'cyan',
            'html_attr_value': 'green',
            'entity': 'yellow',
            'link': 'lightblue',
            'image': 'lightblue',
            'bold': 'lightmagenta',
            'italic': 'magenta',
            'strike': 'lightred',
            'codeblock': 'cyan',
        }
    )

# TODO: !
@register_syntaxhighlighter('assembly', '.asm', '.s', '.S', '.nasm', '.a51', '.inc', '.masm', '.yasm', '.z80', '.6502', '.arm', '.riscv', '.wat', '.wast')
def _assembly_highlighter():
    return dict(
        # No instruction table: an assembly statement is always
        #     [label:] mnemonic operands
        # and wasm/wat writes the same thing as a folded '(opcode ...)'. Matching
        # the shape of a line means x86, arm, riscv, wasm and future dialects all
        # work without adding every mnemonic by hand.
        extra_plain_patterns=(
            # gas preprocessor lines (#include, #define, ...)
            r"(?P<hashpreproc>\#(?i:(?:define|include|undef|ifdef|ifndef|if|elif|else|endif|pragma|line|error|warning|ident))\b[^\n]*)",
            # '#' is a comment in riscv/gas, but an immediate prefix in arm. Treat
            # it as a comment only when it cannot introduce an immediate value.
            r"(?P<hash_comment>\#(?![0-9+$%(\-])(?!(?:define|include|ifdef|ifndef|if|endif|else|elif|undef|pragma|line|error|warning)\b)[^\n]*)",
            # any gas style directive (.text, .globl, .cfi_*, ...) but keep local
            # labels like .L1: out of this token
            r"(?P<gasdirective>(?<![\w.])\.(?![A-Za-z0-9_.$]*[ \t]*:)[A-Za-z_][\w.$]*)",
            # nasm / masm style directives and data definitions
            r"(?P<directive>(?i:\b(?:db|dw|dd|dq|dt|do|dy|dz|resb|resw|resd|resq|rest|equ|times|section|segment|ends|global|extern|public|bits|org|align|incbin|use16|use32|use64|proc|endp)\b))",
            # assembler preprocessor (%define, %include, ...)
            r"(?P<asmpreproc>(?i:(?<![\w])%(?:define|include|macro|endmacro|if|ifdef|ifndef|else|elif|endif|xdefine|assign|rep|endrep|undef|error|warning|line|push|pop|pathsearch|strlen|substr|deftok|rotate)\b))",
            # the whole instruction line: an arbitrary mnemonic, optionally
            # preceded by one or more labels. This is the pattern that replaces
            # the per-architecture instruction lists.
            r"^[ \t]*(?:(?P<line_label>[A-Za-z_.$?][\w.$?@]*|[0-9]+)[ \t]*:[ \t]*)*(?P<instruction>[A-Za-z_][\w.$]*)(?=[ \t]|$)",
            # a label on a line of its own
            r"(?m:^[ \t]*)(?P<label>(?:[A-Za-z_.$?][\w.$?@]*|[0-9]+)(?:[ \t]*:))",
            # wasm/wat opcodes: (i32.add ...), (local.get 0), (func ...), ...
            # the lookbehinds keep the '(' free for the symbol pattern and only
            # treat '(' as a wat opener at line/whitespace/nested-'(' positions,
            # so arithmetic like -(SYMBOL) or memory operands like 0(a0) are not
            # mistaken for folded opcodes
            r"(?<![^\s(]\()(?<=\()[\t ]*(?P<wat_opcode>[A-Za-z_][\w.$-]*)",
            # dotted opcodes in flat wasm/arm/riscv code: i32.add, b.eq, c.addi
            r"(?P<dotted_opcode>\b[A-Za-z_][\w]*\.[A-Za-z_][\w.]*(?![\w]))",
            # registers by shape instead of by name: %rax, r8d, x0, w1, a0, t3,
            # v31, sp, lr, A, IX, ... across x86, arm, riscv, z80, 6502, 8051
            r"(?P<register>(?<![\w.$%@])(?i:%?(?:(?:xmm|ymm|zmm|mm|st|cr|dr|k)[0-9]+|[re][abcd]x|[abcd][xlh]|r[bs]p|r[sd]i|[sd]i|[bs]p|rip|rflags|eflags|[cdsegf]s|[rxwvqdshbfatc][0-9]{1,2}[a-z]?|sp|lr|pc|fp|ip|ra|gp|tp|zero|xzr|wzr|dptr|acc|psw|ix|iy|af|bc|de|hl|[a-z]))(?![\w]))",
            # location counter / assembler variables ($, $foo, %foo)
            r"(?P<sigil>(?<![\w])[$%](?:[A-Za-z_][\w.]*)?(?![A-Za-z_]))",
            # any other bare identifier is an operand (symbol, local, constant, ...)
            r"(?P<operand>(?<![\w.$%@])[A-Za-z_][\w.$@]*(?![\w]))",
            r"(?P<symbols>[\[\]\{\}\(\)\+\-\*\/\=\<\>\&\|\^\~\!\?\:\,\;\@])",
        ),
        extra_group_to_token={
            'hashpreproc': 'asmpreproc',
            'hash_comment': TOKEN_COMMENT,
            'gasdirective': 'directive',
            'directive': 'directive',
            'asmpreproc': 'asmpreproc',
            'line_label': 'label',
            'instruction': TOKEN_KEYWORD,
            'label': 'label',
            'wat_opcode': TOKEN_KEYWORD,
            'dotted_opcode': TOKEN_KEYWORD,
            'register': 'register',
            'sigil': 'sigil',
            'operand': 'operand',
            'symbols': 'symbols',
        },
        number_pattern=r"""
        (?<![0-9A-Za-z_.])
        (?:
            0[xX][0-9a-fA-F](?:_?[0-9a-fA-F])* |
            0[bB][01](?:_?[01])* |
            0[oO][0-7](?:_?[0-7])* |
            [0-9][0-9a-fA-F]*[hH] |
            [01]+[bB] |
            [0-7]+[oOqQ] |
            [+-]?(?:\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?|\.\d[\d_]*)
        )
        (?![0-9A-Za-z_.])
        """,
        simple_string_pattern=r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'",
        # ';' covers nasm/masm/most hand written asm, '//' covers arm and others.
        # '#' is handled by a pattern above because it is ambiguous (immediate vs comment).
        line_comment_prefixes=(';', '//'),
        # wasm/wat block comments: (; ... ;)
        multiline_delimiters=(r'\(;',),
        multiline_end_delimiters={r'\(;': r';\)'},
        state_token_map={r'\(;': TOKEN_COMMENT},
        delimiter_escape_char='\\',
        token_color_map={
            TOKEN_KEYWORD: 'lightblue',
            TOKEN_NUMBER: 'lightred',
            TOKEN_STRING: 'green',
            'directive': 'magenta',
            'asmpreproc': 'magenta',
            'register': 'lightgreen',
            'label': 'yellow',
            'sigil': 'lightcyan',
            'operand': 'lightcyan',
            'symbols': 'yellow',
        }
    )

@register_syntaxhighlighter('json', '.json', '.jsonc', '.json5', '.geojson', '.ndjson', '.jsonl')
def _json_highlighter():
    return dict(
        lex_keywords=('true', 'false', 'null'),
        extra_plain_patterns=(
            # string keys have a colon after them, so they can be told apart from
            # string values. string patterns live here (and not in
            # simple_string_pattern) to keep that ordering under our control.
            r"(?P<key>\"(?:\\.|[^\"\\\n])*\"(?=\s*:))",
            r"(?P<string>\"(?:\\.|[^\"\\\n])*\")",
        ),
        extra_group_to_token={
            'key': 'key',
            'string': TOKEN_STRING,
        },
        number_pattern=r"""-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?""",
        # comment support for the jsonc / json5 variants
        line_comment_prefixes=('//',),
        token_color_map={
            TOKEN_KEYWORD: 'yellow',
            TOKEN_NUMBER: 'red',
            'key': 'magenta',
        }
    )

# TODO: !
@register_syntaxhighlighter('shell', '.sh', '.bash', '.zsh', '.ksh', '.fish', '.profile', '.command', filenames=('.bashrc', '.zshrc', '.bash_profile', '.bash_aliases', '.bash_login', '.zprofile', '.zlogin'))
def _shell_highlighter():
    return dict(
        lex_keywords=(
            'if', 'then', 'elif', 'else', 'fi', 'for', 'while', 'until', 'do', 'done',
            'case', 'esac', 'in', 'function', 'select', 'time', 'coproc',
            'local', 'declare', 'typeset', 'export', 'readonly', 'return', 'break',
            'continue', 'exit', 'eval', 'exec', 'set', 'unset', 'shift', 'trap',
            'source', 'alias', 'unalias', 'let', 'read', 'echo', 'printf', 'cd', 'pwd',
            'test', 'getopts', 'wait', 'kill', 'builtin', 'command', 'type', 'hash',
            'umask', 'ulimit', 'true', 'false',
            'setopt', 'unsetopt', 'autoload', 'emulate', 'zstyle', 'bindkey',
            'zmodload', 'compdef', 'compinit',
            # fish
            'begin', 'end', 'and', 'or', 'not', 'switch', 'string', 'contains',
            'math', 'status', 'count', 'random', 'abbr', 'complete', 'set_color',
            'commandline', 'functions', 'jobs', 'disown',
        ),
        extra_plain_patterns=(
            # '#' starts a comment only at the beginning of a word: whitespace,
            # start of line, or a shell operator. This keeps $# and ${var#x}
            # intact (the generic tokenizer would otherwise end the line early).
            r"(?P<comment>(?:(?<!\S)|(?<=[;|&()<>]))#[^\n]*)",
            # fish: set [-flags] name
            r"(?<=set )(?:(?P<fish_set_flag>-(?:gx|gxl|Ug|g|l|U|q|e|a)|--(?:export|local|global|universal|query|erase|append))[ \t]+)?(?:(?P<fish_set_flag2>-(?:gx|gxl|Ug|g|l|U|q|e|a)|--(?:export|local|global|universal|query|erase|append))[ \t]+)?(?P<fish_var>[A-Za-z_][A-Za-z0-9_]*)",
            # fish: function name
            r"(?P<fish_func_name>(?<=function )[A-Za-z_][A-Za-z0-9_]*)",
            # parameter expansion: ${...}, $name, $name[...], $1, $@, $?, ...
            r"(?P<variable>\$\{(?:[^{}\n]|\{[^{}\n]*\})*\}|\$(?:\+[A-Za-z_][A-Za-z0-9_]*(?:\[[^\]\n]+\])?|[A-Za-z_][A-Za-z0-9_]*(?:\[[^\]\n]+\])?|[0-9@#?$!*\-]))",
            # assignment targets, including subscripted zsh/bash assignments
            r"(?P<assign_var>(?<![\w?&=/])[A-Za-z_][A-Za-z0-9_]*(?:\[[^\]\n]+\])?(?=[ \t]*(?:\+=|=(?![=~]))))",
            # function definitions: name() { ... }
            r"(?P<function_name>\b[A-Za-z_][A-Za-z0-9_]*(?=[ \t]*\(\)[ \t]*\{))",
            # command/test options: -q, -euo, --long, -Uz, ...
            r"(?P<flag>(?<![\w-])--?[A-Za-z][\w-]*)",
            # operators, longest first so ||, &&, +=, [[ are not split up
            r"(?P<operator>\[\[|\]\]|\|\||&&|<<<|<<-|<<|>>|&>>|&>|>&|<&|<>|--|\+=|-=|\?=|==|!=|=~|=|\!|[(){}\[\]]|[;:&|]|[+*/%])",
        ),
        extra_group_to_token={
            'comment': TOKEN_COMMENT,
            'fish_set_flag': TOKEN_KEYWORD,
            'fish_set_flag2': TOKEN_KEYWORD,
            'fish_var': 'variable',
            'fish_func_name': 'variable',
            'variable': 'variable',
            'assign_var': 'variable',
            'function_name': 'variable',
            'flag': TOKEN_KEYWORD,
            'operator': 'operator',
        },
        number_pattern=r"""\b\d+\b""",
        simple_string_pattern=r"'(?:[^'\n])*'|\"(?:\\.|[^\"\\\n])*\"",
        token_color_map={
            TOKEN_KEYWORD: 'lightblue',
            'variable': 'lightcyan',
            'operator': 'yellow',
        }
    )


@register_syntaxhighlighter('c#', '.cs', '.csx', '.cake')
def _cs_highlighter():
    return dict(
        lex_keywords=(
            'abstract', 'as', 'base', 'bool', 'break', 'byte', 'case', 'catch', 'char',
            'checked', 'class', 'const', 'continue', 'decimal', 'default', 'delegate', 'do',
            'double', 'else', 'enum', 'event', 'explicit', 'extern', 'false', 'finally',
            'fixed', 'float', 'for', 'foreach', 'goto', 'if', 'implicit', 'in', 'int',
            'interface', 'internal', 'is', 'lock', 'long', 'namespace', 'new', 'null',
            'object', 'operator', 'out', 'override', 'params', 'private', 'protected',
            'public', 'readonly', 'ref', 'return', 'sbyte', 'sealed', 'short', 'sizeof',
            'stackalloc', 'static', 'string', 'struct', 'switch', 'this', 'throw', 'true',
            'try', 'typeof', 'uint', 'ulong', 'unchecked', 'unsafe', 'ushort', 'using',
            'virtual', 'void', 'volatile', 'while',
            # contextual keywords
            'add', 'allows', 'alias', 'and', 'ascending', 'args', 'async', 'await', 'by',
            'closed', 'descending', 'dynamic', 'equals', 'extension', 'field', 'file',
            'from', 'get', 'global', 'group', 'init', 'into', 'join', 'let', 'managed',
            'nameof', 'nint', 'not', 'notnull', 'nuint', 'on', 'or', 'orderby', 'partial',
            'partial', 'record', 'remove', 'required', 'safe', 'scoped', 'select', 'set',
            'unmanaged', 'union', 'value', 'var', 'when', 'where', 'with', 'yield',
        ),
        extra_plain_patterns=(
            # preprocessor directives (#if, #region, #pragma, ...)
            r"(?P<preprocessor>^[ \t]*#[ \t]*(?:if|else|elif|endif|define|undef|region|endregion|pragma|line|error|warning|nullable|load)\b[^\n]*)",
            # attributes ([Serializable], [Obsolete("...")])
            r"(?P<attribute>\[[A-Za-z_][\w.]*(?:\([^()\n]*\))?\])",
            r"(?P<symbols>[\[\]\{\}\(\)\+\-\*\/\=\%\<\>\&\|\^\~\.\!\?\:\,\;])",
        ),
        extra_group_to_token={
            'preprocessor': 'preprocessor',
            'attribute': 'attribute',
            'symbols': 'symbols',
        },
        number_pattern=r"""
    (?<![0-9A-Za-z_.])
    (?:
        0[bB][01_]+ |
        0[xX][0-9a-fA-F_]+ |
        \d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?[fFdDmMuUlL]*
    )
    (?![0-9A-Za-z_.])
    """,
        # interpolated ($"..."), verbatim (@"...") and regular string literals
        simple_string_pattern=r"\$?@?\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'",
        line_comment_prefixes=('//',),
        multiline_delimiters=(r'/\*',),
        multiline_end_delimiters={r'/\*': r'\*/'},
        state_token_map={r'/\*': TOKEN_COMMENT},
        token_color_map={
            TOKEN_NUMBER: 'lightred',
            'preprocessor': 'blue',
            'attribute': 'lightmagenta',
            'symbols': 'yellow',
        }
    )
