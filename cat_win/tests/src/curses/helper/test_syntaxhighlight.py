from unittest import TestCase
from unittest.mock import patch
import re
import cat_win.src.curses.helper.syntaxhighlight as syntaxhighlight_module
from cat_win.src.curses.helper.syntaxhighlight import (
    _SYNTAXHIGHLIGHTERS,
    _HL_NAME_BY_KEY,
    _HL_EXT_BY_NAME,
)

from cat_win.src.curses.helper.syntaxhighlight import (
    SyntaxHighlighter,
    register_syntaxhighlighter,
    TOKEN_KEYWORD,
    TOKEN_BUILTIN,
    TOKEN_NUMBER,
    TOKEN_COMMENT,
    TOKEN_STRING,
)


class TestSyntaxHighlighter(TestCase):
    def setUp(self):
        self._plugins_by_name = dict(SyntaxHighlighter._plugins_by_name)
        self._plugins_by_extension = dict(SyntaxHighlighter._plugins_by_extension)
        self._plugins_by_filename = dict(SyntaxHighlighter._plugins_by_filename)
        self._extensions_by_name = dict(SyntaxHighlighter._extensions_by_name)
        self._factories = dict(_SYNTAXHIGHLIGHTERS)
        self._names_by_key = dict(_HL_NAME_BY_KEY)
        self._extensions_by_highlighter = dict(_HL_EXT_BY_NAME)
        self.python = SyntaxHighlighter.get_plugin('python')

    def tearDown(self):
        SyntaxHighlighter._plugins_by_name.clear()
        SyntaxHighlighter._plugins_by_name.update(self._plugins_by_name)
        SyntaxHighlighter._plugins_by_extension.clear()
        SyntaxHighlighter._plugins_by_extension.update(self._plugins_by_extension)
        SyntaxHighlighter._plugins_by_filename.clear()
        SyntaxHighlighter._plugins_by_filename.update(self._plugins_by_filename)
        SyntaxHighlighter._extensions_by_name.clear()
        SyntaxHighlighter._extensions_by_name.update(self._extensions_by_name)
        _SYNTAXHIGHLIGHTERS.clear()
        _SYNTAXHIGHLIGHTERS.update(self._factories)
        _HL_NAME_BY_KEY.clear()
        _HL_NAME_BY_KEY.update(self._names_by_key)
        _HL_EXT_BY_NAME.clear()
        _HL_EXT_BY_NAME.update(self._extensions_by_highlighter)

    def test_python_plugin_tokenize_line(self):
        tokens, _ = self.python.tokenize_line("if int(value) == 10: print('x') # c")
        token_types = [token_type for _, _, token_type in tokens]
        self.assertIn('keyword', token_types)
        self.assertIn('builtin', token_types)
        self.assertIn('number', token_types)
        self.assertIn('string', token_types)
        self.assertIn('comment', token_types)

    def test_python_plugin_multiline_string(self):
        line_a_tokens, state_a = self.python.tokenize_line('x = """hello')
        line_b_tokens, state_b = self.python.tokenize_line('world""" + str(1)', state_a)

        self.assertIsNotNone(state_a)
        self.assertIsNone(state_b)
        self.assertTrue(any(token_type == 'string' for _, _, token_type in line_a_tokens))
        self.assertTrue(any(token_type == 'string' for _, _, token_type in line_b_tokens))
        self.assertTrue(any(token_type == 'builtin' for _, _, token_type in line_b_tokens))

    def test_python_plugin_multiline_string_across_empty_line(self):
        _, state_a = self.python.tokenize_line('x = """hello')
        empty_tokens, state_b = self.python.tokenize_line('', state_a)
        line_c_tokens, state_c = self.python.tokenize_line('world""" + int(2)', state_b)

        self.assertIsNotNone(state_a)
        self.assertIsNotNone(state_b)
        self.assertListEqual(empty_tokens, [])
        self.assertIsNone(state_c)
        self.assertTrue(any(token_type == 'string' for _, _, token_type in line_c_tokens))
        self.assertTrue(any(token_type == 'builtin' for _, _, token_type in line_c_tokens))

    def test_register_language(self):
        @register_syntaxhighlighter('toy_lang_simple', '.toys')
        def _toy_highlighter():
            return dict(
                lex_keywords=('let', 'fn'),
                lex_builtins=('len',),
                number_pattern=r"\b\d+\b",
                line_comment_prefixes=('//',),
                multiline_delimiters=(r'/\*',),
                multiline_end_delimiters={r'/\*': r'\*/'},
                state_token_map={r'/\*': 'comment'},
                simple_string_pattern=r'"(?:\\.|[^"\\\n])*"',
            )

        toy = SyntaxHighlighter.get_plugin('toy_lang_simple')

        tokens_a, state_a = toy.tokenize_line('let x = len(a) /* hello')
        tokens_b, state_b = toy.tokenize_line('world */ fn y = 3', state_a)

        self.assertIsNotNone(state_a)
        self.assertIsNone(state_b)
        self.assertTrue(any(token_type == 'keyword' for _, _, token_type in tokens_a))
        self.assertTrue(any(token_type == 'builtin' for _, _, token_type in tokens_a))
        self.assertTrue(any(token_type == 'comment' for _, _, token_type in tokens_a))
        self.assertTrue(any(token_type == 'comment' for _, _, token_type in tokens_b))

    def test_python_tokenize_numbers(self):
        tokens, _ = self.python.tokenize_line('x = 1234 + 0xFF + 3.14')
        types = [t for _, _, t in tokens]
        self.assertIn('number', types)

    def test_toml_datetime_formats(self):
        toml = SyntaxHighlighter.get_plugin('toml')

        datetimes = (
            '1979-05-27T07:32:00Z',              # offset datetime
            '1979-05-27T00:32:00-07:00',         # offset datetime
            '1979-05-27T00:32:00.999999-07:00',  # offset datetime, fraction
            '1979-05-27T07:32:00',               # local datetime
            '1979-05-27T00:32:00.999999',        # local datetime, fraction
            '1979-05-27',                        # local date
            '07:32:00',                          # local time
            '00:32:00.999999',                   # local time, fraction
            '1979-05-27t07:32:00z',              # lowercase separators
            '1979-05-27T07:32:00+00:00',         # plus-signed offset
            '1979-05-27 07:32:00',               # space instead of T
        )

        for value in datetimes:
            tokens, state = toml.tokenize_line(f'key = {value}')
            self.assertIsNone(state)
            self.assertEqual(
                [token for token in tokens if token[2] == TOKEN_NUMBER],
                [(len('key = '), len('key = ') + len(value), TOKEN_NUMBER)],
                msg=f'{value!r} must be a single number token',
            )

    def test_python_tokenize_keywords_and_builtins(self):
        tokens, _ = self.python.tokenize_line('if isinstance(x, int): print("ok")')
        types = [t for _, _, t in tokens]
        self.assertIn('keyword', types)
        self.assertIn('builtin', types)

    def test_python_tokenize_comment(self):
        tokens, _ = self.python.tokenize_line('x = 1 # comment here')
        self.assertTrue(any(t == 'comment' for _, _, t in tokens))

    def test_python_tokenize_string(self):
        tokens, _ = self.python.tokenize_line('s = "hello"')
        self.assertTrue(any(t == 'string' for _, _, t in tokens))

    def test_python_multiline_string_state(self):
        _, state = self.python.tokenize_line('s = """hello')
        self.assertIsNotNone(state)
        tokens2, state2 = self.python.tokenize_line('world"""', state)
        self.assertIsNone(state2)
        self.assertTrue(any(t == 'string' for _, _, t in tokens2))

    def test_register_requires_name_and_extensions(self):
        with self.assertRaises(ValueError):
            SyntaxHighlighter.register('', ('.x',))
        with self.assertRaises(ValueError):
            SyntaxHighlighter.register('xlang', ())

    def test_highlighter_is_built_only_on_lookup(self):
        calls = []

        @register_syntaxhighlighter('lazy-test', '.lazy')
        def _lazy_highlighter():
            calls.append(1)
            return dict()

        self.assertEqual(calls, [])
        plugin = SyntaxHighlighter.get_plugin('.lazy')
        self.assertEqual(calls, [1])
        self.assertIs(plugin, SyntaxHighlighter.get_plugin('lazy-test'))
        self.assertEqual(calls, [1])

    def test_build_plain_regex_and_tokens_empty(self):
        plain, group_map = SyntaxHighlighter._build_plain_regex_and_tokens()
        self.assertIsNone(plain)
        self.assertEqual(group_map[TOKEN_KEYWORD], TOKEN_KEYWORD)
        self.assertEqual(group_map[TOKEN_BUILTIN], TOKEN_BUILTIN)
        self.assertEqual(group_map[TOKEN_NUMBER], TOKEN_NUMBER)

    def test_build_plain_regex_and_tokens_with_patterns(self):
        plain, group_map = SyntaxHighlighter._build_plain_regex_and_tokens(
            lex_keywords=('if',),
            lex_builtins=('print',),
            number_pattern=r'\d+',
            extra_plain_patterns=(r'(?P<extra>x+)',),
            extra_group_to_token={'extra': 'extra'}
        )

        self.assertIsNotNone(plain)
        self.assertEqual(group_map['extra'], 'extra')
        self.assertIsNotNone(plain.search('if'))
        self.assertIsNotNone(plain.search('print('))
        self.assertIsNotNone(plain.search('123'))
        self.assertIsNotNone(plain.search('xxx'))

    def test_register_and_get_plugin(self):
        @register_syntaxhighlighter('xlang', '.x')
        def _xlang_highlighter():
            return dict(
                lex_keywords=('if',),
                simple_string_pattern=r'"(?:\\.|[^"\\\n])*"',
                line_comment_prefixes=('#',),
                multiline_delimiters=(r'/\*',),
                multiline_end_delimiters={r'/\*': r'\*/'},
                state_token_map={r'/\*': TOKEN_COMMENT},
            )

        self.assertIsNone(SyntaxHighlighter.get_plugin(None))
        plugin_by_name = SyntaxHighlighter.get_plugin('xlang')
        plugin_by_ext = SyntaxHighlighter.get_plugin('.x')
        self.assertIsNotNone(plugin_by_name)
        self.assertIs(plugin_by_name, plugin_by_ext)
        self.assertEqual(plugin_by_name.name, 'xlang')

    def test_register_uses_end_delimiters_as_start_when_missing(self):
        @register_syntaxhighlighter('endmap-only', '.em')
        def _endmap_highlighter():
            return dict(
                multiline_end_delimiters={r'/\*': r'\*/'},
            )

        plugin = SyntaxHighlighter.get_plugin('.em')
        self.assertIsNotNone(plugin)
        self.assertEqual(len(plugin.multiline_delimiters), 1)
        self.assertIsNotNone(plugin.multiline_delimiters[0].search('/*'))

    def test_get_available_plugins_sorted_without_building(self):
        calls = []

        @register_syntaxhighlighter('zz-test', '.zz')
        def _zz_highlighter():
            calls.append('zz')
            return dict()

        @register_syntaxhighlighter('aa-test', '.aa')
        def _aa_highlighter():
            calls.append('aa')
            return dict()

        ext_map = SyntaxHighlighter.get_available_plugins()
        keys = list(ext_map.keys())
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(ext_map['aa-test'], ('.aa',))
        self.assertEqual(ext_map['zz-test'], ('.zz',))
        self.assertEqual(calls, [])

    def test_registry_is_keyed_by_highlighter_name(self):
        @register_syntaxhighlighter('keyed-test', '.keyed', '.alias', filenames=('.keyedrc',))
        def _keyed_highlighter():
            return dict()

        self.assertEqual(len([k for k in _SYNTAXHIGHLIGHTERS if k == 'keyed-test']), 1)
        self.assertNotIn('.keyed', _SYNTAXHIGHLIGHTERS)
        self.assertEqual(_HL_NAME_BY_KEY['.keyed'], 'keyed-test')
        self.assertEqual(_HL_NAME_BY_KEY['.alias'], 'keyed-test')
        self.assertEqual(_HL_NAME_BY_KEY['.keyedrc'], 'keyed-test')

    def test_tokenize_line_active_state_no_end(self):
        start = re.compile(r'/\*')
        end = re.compile(r'\*/')
        highlighter = SyntaxHighlighter(
            name='test',
            plain_pattern=None,
            plain_group_to_token={},
            simple_string_pattern=None,
            line_comment_prefixes=(),
            multiline_delimiters=(start,),
            multiline_end_map={start: end},
            delimiter_escape_char='\\',
            state_token_map={start: TOKEN_COMMENT},
            token_color_map={},
        )

        tokens, new_state = highlighter.tokenize_line('still open', (start, end))
        self.assertEqual(tokens, [(0, len('still open'), TOKEN_COMMENT)])
        self.assertEqual(new_state, (start, end))

    def test_tokenize_line_empty_with_active_state(self):
        start = re.compile(r'/\*')
        end = re.compile(r'\*/')
        highlighter = SyntaxHighlighter(
            name='test',
            plain_pattern=None,
            plain_group_to_token={},
            simple_string_pattern=None,
            line_comment_prefixes=(),
            multiline_delimiters=(start,),
            multiline_end_map={start: end},
            delimiter_escape_char='\\',
            state_token_map={start: TOKEN_COMMENT},
            token_color_map={},
        )

        tokens, state = highlighter.tokenize_line('', (start, end))
        self.assertEqual(tokens, [])
        self.assertEqual(state, (start, end))

    def test_tokenize_line_active_state_with_end(self):
        start = re.compile(r'/\*')
        end = re.compile(r'\*/')
        highlighter = SyntaxHighlighter(
            name='test',
            plain_pattern=None,
            plain_group_to_token={},
            simple_string_pattern=None,
            line_comment_prefixes=(),
            multiline_delimiters=(start,),
            multiline_end_map={start: end},
            delimiter_escape_char='\\',
            state_token_map={start: TOKEN_COMMENT},
            token_color_map={},
        )

        tokens, new_state = highlighter.tokenize_line('close */ text', (start, end))
        self.assertEqual(tokens[0], (0, 8, TOKEN_COMMENT))
        self.assertIsNone(new_state)

    def test_tokenize_line_comment_and_plain_tokens(self):
        plain, token_map = SyntaxHighlighter._build_plain_regex_and_tokens(
            lex_keywords=('if',),
            number_pattern=r'\d+'
        )
        highlighter = SyntaxHighlighter(
            name='test',
            plain_pattern=plain,
            plain_group_to_token=token_map,
            simple_string_pattern=None,
            line_comment_prefixes=('#',),
            multiline_delimiters=(),
            multiline_end_map={},
            delimiter_escape_char='\\',
            state_token_map={},
            token_color_map={},
        )

        tokens, new_state = highlighter.tokenize_line('if 12 # comment')
        self.assertIn((0, 2, TOKEN_KEYWORD), tokens)
        self.assertIn((3, 5, TOKEN_NUMBER), tokens)
        self.assertEqual(tokens[-1], (6, len('if 12 # comment'), TOKEN_COMMENT))
        self.assertIsNone(new_state)

    def test_tokenize_line_multi_group_match_emits_token_per_group(self):
        # A single plain-pattern match can participate in several named
        # groups at once (e.g. markdown's image pattern covers both the
        # alt-text and the url part). Every participating group must become
        # its own token with its own span, instead of the whole match being
        # colored with the last matched group's token type only.
        plain, token_map = SyntaxHighlighter._build_plain_regex_and_tokens(
            extra_plain_patterns=(
                r"(?P<head>!\[[^\]\n]*\])(?P<url>\([^)\n]*\))",
            ),
            extra_group_to_token={'head': 'head', 'url': 'url'},
        )
        highlighter = SyntaxHighlighter(
            name='test',
            plain_pattern=plain,
            plain_group_to_token=token_map,
            simple_string_pattern=None,
            line_comment_prefixes=(),
            multiline_delimiters=(),
            multiline_end_map={},
            delimiter_escape_char='\\',
            state_token_map={},
            token_color_map={},
        )

        tokens, state = highlighter.tokenize_line('![alt](https://x.io/img.png)')

        self.assertIsNone(state)
        # previously this yielded [(0, 28, 'url')]: one token spanning the
        # entire match, typed by the last group only.
        self.assertEqual(tokens, [(0, 6, 'head'), (6, 28, 'url')])
        # tokens must stay ascending and non-overlapping for the renderer.
        for (_, end_a, _), (start_b, _, _) in zip(tokens, tokens[1:]):
            self.assertLessEqual(end_a, start_b)

    def test_tokenize_line_simple_string(self):
        highlighter = SyntaxHighlighter(
            name='test',
            plain_pattern=None,
            plain_group_to_token={},
            simple_string_pattern=re.compile(r'"(?:\\.|[^"\\\n])*"'),
            line_comment_prefixes=(),
            multiline_delimiters=(),
            multiline_end_map={},
            delimiter_escape_char='\\',
            state_token_map={},
            token_color_map={},
        )

        tokens, _ = highlighter.tokenize_line('x = "ab"')
        self.assertIn((4, 8, TOKEN_STRING), tokens)

    def test_tokenize_line_multiline_delimiter_and_escape(self):
        start = re.compile(r'"""')
        end = re.compile(r'"""')
        highlighter = SyntaxHighlighter(
            name='test',
            plain_pattern=None,
            plain_group_to_token={},
            simple_string_pattern=None,
            line_comment_prefixes=(),
            multiline_delimiters=(start,),
            multiline_end_map={start: end},
            delimiter_escape_char='\\',
            state_token_map={start: TOKEN_STRING},
            token_color_map={},
        )

        # Escaped delimiter should be ignored as a start delimiter.
        tokens, state = highlighter.tokenize_line('\\""" not-a-start')
        self.assertEqual(tokens, [])
        self.assertIsNone(state)

        # Real start without end should keep state active.
        tokens, state = highlighter.tokenize_line('"""open')
        self.assertEqual(tokens, [(0, len('"""open'), TOKEN_STRING)])
        self.assertIsNotNone(state)

    def test_tokenize_line_skips_invalid_or_empty_matches(self):
        class _FakeMatch:
            def __init__(self, groups):
                # groups maps group name -> (value, span)
                self._groups = groups

            def groupdict(self):
                return {name: value for name, (value, _) in self._groups.items()}

            def span(self, group_name=None):
                if group_name is None:
                    raise ValueError
                return self._groups[group_name][1]

        class _FakePattern:
            def finditer(self, _segment):
                # Cover all skip paths deterministically:
                # - group not present in the mapping -> skipped
                # - unknown mapped token -> skipped
                # - zero-length mapped token -> skipped
                return iter(
                    [
                        _FakeMatch({}),
                        _FakeMatch({'unknown': ('x', (0, 1))}),
                        _FakeMatch({'known': ('x', (1, 1))}),
                    ]
                )

        highlighter = SyntaxHighlighter(
            name='test',
            plain_pattern=_FakePattern(),
            plain_group_to_token={'known': 'known'},
            simple_string_pattern=None,
            line_comment_prefixes=('#',),
            multiline_delimiters=(),
            multiline_end_map={},
            delimiter_escape_char='\\',
            state_token_map={},
            token_color_map={},
        )

        tokens, state = highlighter.tokenize_line('ab#')
        # unknown token and unnamed groups are dropped, zero-length known is dropped.
        self.assertEqual(tokens, [(2, 3, TOKEN_COMMENT)])
        self.assertIsNone(state)

    def test_tokenize_line_delimiter_callable_end_same_line(self):
        start = re.compile(r'/\*')
        highlighter = SyntaxHighlighter(
            name='test',
            plain_pattern=None,
            plain_group_to_token={},
            simple_string_pattern=None,
            line_comment_prefixes=(),
            multiline_delimiters=(start,),
            multiline_end_map={start: lambda _m: r'\*/'},
            delimiter_escape_char='\\',
            state_token_map={start: TOKEN_COMMENT},
            token_color_map={},
        )

        tokens, state = highlighter.tokenize_line('/*abc*/x')
        self.assertEqual(tokens[0], (0, 7, TOKEN_COMMENT))
        self.assertIsNone(state)

    def test_tokenize_line_fallback_index_increment(self):
        # Force the safety fallback path by mutating TYPE_SIMPLE_STRING between
        # next_type assignment and the next_type branch checks.
        class _MutatingPattern:
            def finditer(self, _segment):
                syntaxhighlight_module.TYPE_SIMPLE_STRING = 'mutated-simple'
                return iter(())

        highlighter = SyntaxHighlighter(
            name='test',
            plain_pattern=_MutatingPattern(),
            plain_group_to_token={},
            simple_string_pattern=re.compile(r'x'),
            line_comment_prefixes=(),
            multiline_delimiters=(),
            multiline_end_map={},
            delimiter_escape_char='\\',
            state_token_map={},
            token_color_map={},
        )

        with patch('cat_win.src.curses.helper.syntaxhighlight.TYPE_SIMPLE_STRING', 'simple_string'):
            tokens, state = highlighter.tokenize_line('abcx')
        self.assertEqual(tokens, [])
        self.assertIsNone(state)

    def test_assembly_pattern_based_instructions(self):
        asm = SyntaxHighlighter.get_plugin('assembly')

        def highlighted(line):
            tokens, state = asm.tokenize_line(line)
            self.assertIsNone(state)
            return [(line[start:end], token_type) for start, end, token_type in tokens]

        # an unknown mnemonic still highlights: the mnemonic position, not a
        # fixed instruction list, decides what a keyword is
        self.assertIn(('frobnicate', 'keyword'), highlighted('frobnicate x0, rbx'))
        self.assertIn(('x0', 'register'), highlighted('frobnicate x0, rbx'))

        # wasm/wat folded opcodes use the same rule
        wat = highlighted('(i32.add (local.get 0) (i32.const 1))')
        self.assertIn(('i32.add', 'keyword'), wat)
        self.assertIn(('local.get', 'keyword'), wat)
        self.assertEqual(
            [text for text, token_type in wat if token_type == 'symbols' and text == '('],
            ['(', '(', '('],
        )

        # arithmetic parentheses are not wat opcode openers
        arithmetic = highlighted('CHECK equ -(MAGIC + ARCH + LEN)')
        self.assertEqual(
            [token_type for text, token_type in arithmetic
             if text in ('MAGIC', 'ARCH', 'LEN')],
            ['operand', 'operand', 'operand'],
        )

    def _shell_highlighted(self, line):
        sh = SyntaxHighlighter.get_plugin('shell')
        tokens, state = sh.tokenize_line(line)
        self.assertIsNone(state)
        return [(line[start:end], token_type) for start, end, token_type in tokens]

    def test_shell_bash_constructs(self):
        highlighted = self._shell_highlighted(
            'if [[ -n "${HOME:-}" && $# -gt 0 ]]; then echo ok; fi'
        )
        for text, token_type in (
            ('if', 'keyword'), ('[[', 'operator'), ('-n', 'keyword'),
            ('&&', 'operator'), ('$#', 'variable'), ('-gt', 'keyword'),
            (']]', 'operator'), ('then', 'keyword'), ('fi', 'keyword'),
        ):
            self.assertIn((text, token_type), highlighted)
        # '#' in $# and in a parameter expansion must not start a comment
        self.assertNotIn('comment', [token_type for _, token_type in highlighted])
        self.assertIn(
            ('${var#prefix}', 'variable'),
            self._shell_highlighted('echo ${var#prefix}'),
        )
        self.assertIn(('# trailing', 'comment'), self._shell_highlighted('echo hi # trailing'))
        self.assertIn(('foo', 'variable'), self._shell_highlighted('foo() { :; }'))

    def test_shell_fish_constructs(self):
        highlighted = self._shell_highlighted('set -gx EDITOR vim')
        for text, token_type in (
            ('set', 'keyword'), ('-gx', 'keyword'), ('EDITOR', 'variable'),
        ):
            self.assertIn((text, token_type), highlighted)

        highlighted = self._shell_highlighted(
            "not string match -qr '^foo' -- $x; and echo yes; or echo no"
        )
        for text, token_type in (
            ('not', 'keyword'), ('string', 'keyword'), ('-qr', 'keyword'),
            ('--', 'operator'), ('$x', 'variable'),
            ('and', 'keyword'), ('or', 'keyword'),
        ):
            self.assertIn((text, token_type), highlighted)

        self.assertIn(
            ('end', 'keyword'),
            self._shell_highlighted('if test -n "$HOME"; echo "$HOME"; end'),
        )
        self.assertIn(
            ('greet', 'variable'),
            self._shell_highlighted('function greet --argument name; end'),
        )

    def test_shell_zsh_constructs(self):
        highlighted = self._shell_highlighted(
            "[[ ! -o 'aliases' ]] || p10k_config_opts+=('aliases')"
        )
        for text, token_type in (
            ('[[', 'operator'), ('!', 'operator'), ('-o', 'keyword'),
            (']]', 'operator'), ('||', 'operator'),
            ('p10k_config_opts', 'variable'), ('+=', 'operator'),
        ):
            self.assertIn((text, token_type), highlighted)
        self.assertEqual(
            SyntaxHighlighter.get_plugin('shell').token_color_map['operator'], 'yellow'
        )

        self.assertIn(
            ('map[key]', 'variable'),
            self._shell_highlighted('typeset -A map; map[key]=value'),
        )
        self.assertIn(
            ('$+commands[git]', 'variable'),
            self._shell_highlighted('if (( $+commands[git] )); then echo yes; fi'),
        )
        self.assertIn(
            ('-Uz', 'keyword'),
            self._shell_highlighted('autoload -Uz compinit && compinit'),
        )

    def test_assembly_contextual_hash_and_sigil(self):
        asm = SyntaxHighlighter.get_plugin('assembly')

        # '#' is an arm immediate, but a riscv comment
        arm_tokens, _ = asm.tokenize_line('add x0, x1, #8')
        self.assertNotIn('comment', [token_type for _, _, token_type in arm_tokens])
        riscv_tokens, _ = asm.tokenize_line('addi a0, a0, 1 # increment')
        self.assertIn('comment', [token_type for _, _, token_type in riscv_tokens])

        # '$' prefixes wasm locals, not just hex numbers
        line = '(local.get $x)'
        tokens, _ = asm.tokenize_line(line)
        self.assertIn(('$x', 'sigil'), [(line[start:end], t) for start, end, t in tokens])
