// Json.cs
// Minimal JSON helpers so the IPC layer needs no package. JsonUtility cannot hold arbitrary objects
// (checkpoint state, event data, resumeFrom), so those travel as pre-serialised JSON strings embedded raw.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace SurgiFlow.Runtime.Ipc
{
    /// <summary>Writes one flat JSON object. Usage: new JsonWriter().Str("a","b").Int("n",1).ToString().</summary>
    public sealed class JsonWriter
    {
        readonly StringBuilder _sb = new StringBuilder(128).Append('{');
        bool _first = true;

        JsonWriter Key(string key)
        {
            if (!_first) _sb.Append(',');
            _first = false;
            WriteString(_sb, key);
            _sb.Append(':');
            return this;
        }

        public JsonWriter Str(string key, string value)
        {
            Key(key);
            if (value == null) _sb.Append("null"); else WriteString(_sb, value);
            return this;
        }

        public JsonWriter Int(string key, long value) { Key(key).Append(value.ToString(CultureInfo.InvariantCulture)); return this; }
        public JsonWriter Bool(string key, bool value) { Key(key).Append(value ? "true" : "false"); return this; }

        /// <summary>Embeds already-serialised JSON. Null/empty becomes <paramref name="fallback"/>.
        /// Raw newlines can only be whitespace in valid JSON, so they are flattened to keep the frame on one line.</summary>
        public JsonWriter Raw(string key, string json, string fallback = "{}")
        {
            Key(key);
            string v = string.IsNullOrWhiteSpace(json) ? fallback : json;
            _sb.Append(v.IndexOf('\n') >= 0 || v.IndexOf('\r') >= 0 ? v.Replace('\r', ' ').Replace('\n', ' ') : v);
            return this;
        }

        JsonWriter Append(string s) { _sb.Append(s); return this; }

        public override string ToString() => _sb.ToString() + "}";

        public static void WriteString(StringBuilder sb, string s)
        {
            sb.Append('"');
            foreach (char c in s)
            {
                switch (c)
                {
                    case '"': sb.Append("\\\""); break;
                    case '\\': sb.Append("\\\\"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default:
                        if (c < 0x20) sb.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                        else sb.Append(c);
                        break;
                }
            }
            sb.Append('"');
        }
    }

    /// <summary>Splits a JSON object into its top-level members, keeping each value as raw JSON text.</summary>
    public static class JsonRaw
    {
        /// <summary>Returns null when <paramref name="json"/> is not a well-formed JSON object.</summary>
        public static Dictionary<string, string> ParseObject(string json)
        {
            if (json == null) return null;
            try
            {
                int i = SkipWs(json, 0);
                if (i >= json.Length || json[i] != '{') return null;
                var result = new Dictionary<string, string>(StringComparer.Ordinal);
                i = SkipWs(json, i + 1);
                if (i < json.Length && json[i] == '}') return SkipWs(json, i + 1) == json.Length ? result : null;
                while (true)
                {
                    if (json[i] != '"') return null;
                    int keyEnd = SkipString(json, i);
                    string key = Unquote(json.Substring(i, keyEnd - i));
                    i = SkipWs(json, keyEnd);
                    if (json[i] != ':') return null;
                    int valStart = SkipWs(json, i + 1);
                    int valEnd = SkipValue(json, valStart);
                    result[key] = json.Substring(valStart, valEnd - valStart);
                    i = SkipWs(json, valEnd);
                    if (json[i] == ',') { i = SkipWs(json, i + 1); continue; }
                    if (json[i] == '}') return SkipWs(json, i + 1) == json.Length ? result : null;
                    return null;
                }
            }
            catch (Exception e) when (e is IndexOutOfRangeException || e is ArgumentOutOfRangeException || e is FormatException)
            {
                return null;
            }
        }

        /// <summary>Decodes a raw JSON string literal ("...") into its value. Returns null for JSON null or non-strings.</summary>
        public static string Unquote(string raw)
        {
            if (raw == null || raw.Length < 2 || raw[0] != '"') return null;
            var sb = new StringBuilder(raw.Length);
            for (int i = 1; i < raw.Length - 1; i++)
            {
                char c = raw[i];
                if (c != '\\') { sb.Append(c); continue; }
                char e = raw[++i];
                switch (e)
                {
                    case 'n': sb.Append('\n'); break;
                    case 'r': sb.Append('\r'); break;
                    case 't': sb.Append('\t'); break;
                    case 'b': sb.Append('\b'); break;
                    case 'f': sb.Append('\f'); break;
                    case 'u': sb.Append((char)int.Parse(raw.Substring(i + 1, 4), NumberStyles.HexNumber, CultureInfo.InvariantCulture)); i += 4; break;
                    default: sb.Append(e); break; // \" \\ \/
                }
            }
            return sb.ToString();
        }

        /// <summary>Splits a JSON array into its elements as raw JSON text. Returns null when not a well-formed array.</summary>
        public static List<string> ParseArray(string json)
        {
            if (json == null) return null;
            try
            {
                int i = SkipWs(json, 0);
                if (i >= json.Length || json[i] != '[') return null;
                if (SkipWs(json, SkipValue(json, i)) != json.Length) return null; // validates the whole array first
                var result = new List<string>();
                i = SkipWs(json, i + 1);
                if (json[i] == ']') return result;
                while (true)
                {
                    int end = SkipValue(json, i);
                    result.Add(json.Substring(i, end - i));
                    i = SkipWs(json, end);
                    if (json[i] == ']') return result;
                    i = SkipWs(json, i + 1); // ','
                }
            }
            catch (Exception e) when (e is IndexOutOfRangeException || e is ArgumentOutOfRangeException || e is FormatException)
            {
                return null;
            }
        }

        static int SkipWs(string s, int i)
        {
            while (i < s.Length && (s[i] == ' ' || s[i] == '\t' || s[i] == '\n' || s[i] == '\r')) i++;
            return i;
        }

        /// <summary>Nesting limit for values. Deeper input is rejected so module/procedure parsers never see it.</summary>
        public const int MaxDepth = 64;

        static readonly System.Text.RegularExpressions.Regex Number =
            new System.Text.RegularExpressions.Regex(@"\G-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", System.Text.RegularExpressions.RegexOptions.CultureInvariant);

        // Strict: valid escapes only, no raw control characters (they would also break NDJSON framing).
        static int SkipString(string s, int i)
        {
            for (i++; ; i++)
            {
                char c = s[i];
                if (c == '"') return i + 1;
                if (c < 0x20) throw new FormatException("control character in JSON string");
                if (c != '\\') continue;
                char e = s[++i];
                if (e == 'u')
                {
                    for (int k = 1; k <= 4; k++) if (!Uri.IsHexDigit(s[i + k])) throw new FormatException("bad \\u escape");
                    i += 4;
                }
                else if ("\"\\/bfnrt".IndexOf(e) < 0) throw new FormatException("bad JSON escape");
            }
        }

        // Validating and iterative: containers live on an explicit stack, so hostile nesting cannot overflow the call stack.
        static int SkipValue(string s, int i)
        {
            var closers = new Stack<char>();
            while (true)
            {
                i = SkipWs(s, i);
                char c = s[i];
                if (c == '{' || c == '[')
                {
                    if (closers.Count == MaxDepth) throw new FormatException("JSON nested too deeply");
                    char close = c == '{' ? '}' : ']';
                    i = SkipWs(s, i + 1);
                    if (s[i] == close) i++;
                    else
                    {
                        closers.Push(close);
                        if (close == '}') i = SkipKey(s, i);
                        continue;
                    }
                }
                else i = SkipScalar(s, i);

                while (true) // after a complete value: ',' -> next member, closer -> pop, otherwise done or error
                {
                    if (closers.Count == 0) return i;
                    i = SkipWs(s, i);
                    if (s[i] == ',')
                    {
                        i = SkipWs(s, i + 1);
                        if (closers.Peek() == '}') i = SkipKey(s, i);
                        break;
                    }
                    if (s[i] != closers.Pop()) throw new FormatException("mismatched JSON container");
                    i++;
                }
            }
        }

        static int SkipKey(string s, int i)
        {
            if (s[i] != '"') throw new FormatException("expected JSON key");
            i = SkipWs(s, SkipString(s, i));
            if (s[i] != ':') throw new FormatException("expected ':'");
            return i + 1;
        }

        static int SkipScalar(string s, int i)
        {
            if (s[i] == '"') return SkipString(s, i);
            foreach (string lit in Literals)
                if (string.CompareOrdinal(s, i, lit, 0, lit.Length) == 0) return i + lit.Length;
            var m = Number.Match(s, i);
            if (!m.Success || m.Length == 0) throw new FormatException("bad JSON value");
            return i + m.Length;
        }

        static readonly string[] Literals = { "true", "false", "null" };
    }
}
