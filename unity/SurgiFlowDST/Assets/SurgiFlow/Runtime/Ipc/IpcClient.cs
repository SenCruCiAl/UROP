// IpcClient.cs
// TCP NDJSON client to the desktop shell on 127.0.0.1. A background thread reads, a background thread writes,
// and the main thread drains received frames in Pump() so Unity APIs are only touched on the main thread.
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Threading;
using UnityEngine;

namespace SurgiFlow.Runtime.Ipc
{
    public sealed class IpcClient : IDisposable
    {
        const int ConnectTimeoutMs = 3000;
        /// <summary>Frames allowed to wait in either direction. A peer that floods or stops reading gets dropped
        /// (the shell then treats the session as interrupted) instead of growing memory without bound.</summary>
        public const int MaxQueuedFrames = 1024;

        readonly int _port;
        readonly string _token;
        readonly object _sendLock = new object();
        readonly BlockingCollection<byte[]> _outgoing = new BlockingCollection<byte[]>(MaxQueuedFrames);
        readonly ConcurrentQueue<InMessage> _incoming = new ConcurrentQueue<InMessage>();

        TcpClient _tcp;
        NetworkStream _stream;
        Thread _reader, _writer;
        long _seq;
        volatile bool _closed;
        volatile bool _disconnectPending;

        /// <summary>Raised on the main thread (inside Pump) for every frame from the shell.</summary>
        public event Action<InMessage> MessageReceived;
        /// <summary>Raised once on the main thread when the connection drops for any reason other than Dispose.</summary>
        public event Action Disconnected;

        public bool IsConnected => _tcp != null && !_closed;

        public IpcClient(int port, string token)
        {
            _port = port;
            _token = token ?? throw new ArgumentNullException(nameof(token));
        }

        /// <summary>Connects and queues hello as the very first frame. Throws on failure.</summary>
        public void Connect()
        {
            if (_tcp != null) throw new InvalidOperationException("already connected");
            var tcp = new TcpClient(AddressFamily.InterNetwork) { NoDelay = true };
            if (!tcp.ConnectAsync(IPAddress.Loopback, _port).Wait(ConnectTimeoutMs))
            {
                tcp.Dispose();
                throw new IOException("IPC connect timed out");
            }
            _tcp = tcp;
            _stream = tcp.GetStream();
            Send(seq => OutFrames.Hello(seq, _token)); // first frame, before the writer even starts
            _reader = new Thread(ReadLoop) { IsBackground = true, Name = "SurgiFlow IPC read" };
            _writer = new Thread(WriteLoop) { IsBackground = true, Name = "SurgiFlow IPC write" };
            _reader.Start();
            _writer.Start();
        }

        /// <summary>Thread-safe. <paramref name="build"/> receives the next sequence number; frames go out in seq order.</summary>
        public void Send(Func<long, string> build)
        {
            if (_closed || _tcp == null) return;
            lock (_sendLock)
            {
                byte[] frame;
                try { frame = NdjsonFraming.Encode(build(++_seq)); }
                catch (Exception e) { Debug.LogError("[SurgiFlow] IPC frame not sent: " + e.Message); return; }
                bool queued;
                try { queued = _outgoing.TryAdd(frame); }
                catch (InvalidOperationException) { return; /* closed concurrently; frame is moot */ }
                if (!queued)
                {
                    Debug.LogWarning("[SurgiFlow] IPC send queue full; dropping the connection");
                    Drop();
                }
            }
        }

        /// <summary>Main thread: dispatch received frames, then report a disconnect if one happened.</summary>
        public void Pump()
        {
            while (_incoming.TryDequeue(out var msg)) MessageReceived?.Invoke(msg);
            if (_disconnectPending)
            {
                _disconnectPending = false;
                Disconnected?.Invoke();
            }
        }

        void ReadLoop()
        {
            var framing = new NdjsonFraming();
            var buffer = new byte[16 * 1024];
            var lines = new List<string>();
            try
            {
                while (!_closed)
                {
                    int n = _stream.Read(buffer, 0, buffer.Length);
                    if (n <= 0) break; // shell closed the socket
                    framing.Feed(buffer, 0, n, lines);
                    foreach (var line in lines)
                    {
                        if (_incoming.Count >= MaxQueuedFrames) throw new InvalidDataException("too many unprocessed IPC frames");
                        var msg = InMessage.Parse(line);
                        if (msg != null) _incoming.Enqueue(msg);
                        else Debug.LogWarning("[SurgiFlow] ignored malformed IPC frame");
                    }
                    lines.Clear();
                }
            }
            catch (Exception e) when (e is IOException || e is ObjectDisposedException || e is InvalidDataException || e is SocketException)
            {
                if (!_closed) Debug.LogWarning("[SurgiFlow] IPC read ended: " + e.Message);
            }
            Drop();
        }

        void WriteLoop()
        {
            try
            {
                foreach (var frame in _outgoing.GetConsumingEnumerable())
                    _stream.Write(frame, 0, frame.Length);
            }
            catch (Exception e) when (e is IOException || e is ObjectDisposedException || e is SocketException)
            {
                if (!_closed) Debug.LogWarning("[SurgiFlow] IPC write failed: " + e.Message);
                Drop();
            }
        }

        void Drop()
        {
            if (_closed) return;
            _closed = true;
            _outgoing.CompleteAdding();
            try { _tcp?.Close(); } catch (Exception) { /* already gone */ }
            _disconnectPending = true;
        }

        /// <summary>Flushes queued frames (bounded wait, so a terminating player still sends ended) and closes.</summary>
        public void Dispose()
        {
            if (_tcp == null) return;
            bool wasOpen = !_closed;
            _closed = true;
            _outgoing.CompleteAdding();
            if (wasOpen) _writer?.Join(500);
            try { _tcp.Close(); } catch (Exception) { /* already gone */ }
            _reader?.Join(500);
        }
    }
}
