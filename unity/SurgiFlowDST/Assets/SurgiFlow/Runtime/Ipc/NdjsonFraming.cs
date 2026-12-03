// NdjsonFraming.cs
// Newline-delimited JSON framing: one UTF-8 JSON object per line, max 1 MiB per line (contract section 1).
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;

namespace SurgiFlow.Runtime.Ipc
{
    /// <summary>Splits an incoming byte stream into lines. Not thread-safe: owned by the reader thread.</summary>
    public sealed class NdjsonFraming
    {
        public const int MaxLineBytes = 1024 * 1024;
        static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);

        readonly MemoryStream _pending = new MemoryStream();

        /// <summary>Feeds bytes and appends every complete line to <paramref name="lines"/>.
        /// Throws <see cref="InvalidDataException"/> when a line exceeds the limit (the caller must drop the connection).</summary>
        public void Feed(byte[] buffer, int offset, int count, List<string> lines)
        {
            int start = offset, end = offset + count;
            for (int i = offset; i < end; i++)
            {
                if (buffer[i] != (byte)'\n') continue;
                Append(buffer, start, i - start);
                Emit(lines);
                start = i + 1;
            }
            Append(buffer, start, end - start);
        }

        void Append(byte[] buffer, int start, int len)
        {
            if (len <= 0) return;
            if (_pending.Length + len > MaxLineBytes) { _pending.SetLength(0); throw new InvalidDataException("NDJSON line exceeds 1 MiB"); }
            _pending.Write(buffer, start, len);
        }

        void Emit(List<string> lines)
        {
            byte[] raw = _pending.GetBuffer();
            int len = (int)_pending.Length;
            if (len > 0 && raw[len - 1] == (byte)'\r') len--;
            _pending.SetLength(0);
            if (len == 0) return; // blank keep-alive lines are ignored
            lines.Add(Utf8.GetString(raw, 0, len));
        }

        /// <summary>Encodes one JSON object as a framed line. JSON must not contain raw newlines (JsonWriter escapes them).</summary>
        public static byte[] Encode(string json)
        {
            if (json.IndexOf('\n') >= 0) throw new ArgumentException("JSON frame contains a raw newline");
            int n = Utf8.GetByteCount(json);
            if (n + 1 > MaxLineBytes) throw new InvalidDataException("NDJSON line exceeds 1 MiB");
            var bytes = new byte[n + 1];
            Utf8.GetBytes(json, 0, json.Length, bytes, 0);
            bytes[n] = (byte)'\n';
            return bytes;
        }
    }
}
