using System.Collections.Generic;
using System.IO;
using System.Text;
using NUnit.Framework;
using SurgiFlow.Runtime.Ipc;

namespace SurgiFlow.Runtime.Tests
{
    public class NdjsonFramingTests
    {
        static byte[] B(string s) => Encoding.UTF8.GetBytes(s);

        [Test]
        public void SplitsLinesAcrossChunks()
        {
            var f = new NdjsonFraming();
            var lines = new List<string>();
            f.Feed(B("{\"a\":1}\n{\"b\""), 0, 12, lines);
            Assert.AreEqual(new[] { "{\"a\":1}" }, lines.ToArray());
            f.Feed(B(":2}\r\n\n{\"c\":\"é\"}\n"), 0, B(":2}\r\n\n{\"c\":\"é\"}\n").Length, lines);
            Assert.AreEqual(new[] { "{\"a\":1}", "{\"b\":2}", "{\"c\":\"é\"}" }, lines.ToArray());
        }

        [Test]
        public void RejectsLineOverOneMiB()
        {
            var f = new NdjsonFraming();
            var chunk = new byte[64 * 1024];
            for (int i = 0; i < chunk.Length; i++) chunk[i] = (byte)'x';
            var lines = new List<string>();
            Assert.Throws<InvalidDataException>(() =>
            {
                for (int i = 0; i < 17; i++) f.Feed(chunk, 0, chunk.Length, lines);
            });
        }

        [Test]
        public void ExactlyOneMiBLineIsAccepted()
        {
            var f = new NdjsonFraming();
            var data = new byte[NdjsonFraming.MaxLineBytes + 1];
            for (int i = 0; i < data.Length - 1; i++) data[i] = (byte)'x';
            data[data.Length - 1] = (byte)'\n';
            var lines = new List<string>();
            f.Feed(data, 0, data.Length, lines);
            Assert.AreEqual(1, lines.Count);
        }

        [Test]
        public void EncodeAppendsNewlineAndRejectsRawNewline()
        {
            var bytes = NdjsonFraming.Encode("{\"x\":1}");
            Assert.AreEqual((byte)'\n', bytes[bytes.Length - 1]);
            Assert.Throws<System.ArgumentException>(() => NdjsonFraming.Encode("{\n}"));
        }
    }

    public class RuntimeArgsTests
    {
        [Test]
        public void ParsesPortAndToken()
        {
            var a = RuntimeArgs.Parse(new[] { "player.exe", "-sf-ipc-port", "50123" }, "abc");
            Assert.AreEqual(50123, a.Port);
            Assert.AreEqual("abc", a.Token);
            Assert.IsFalse(a.IsStandalone);
            Assert.IsFalse(a.ToString().Contains("abc"), "token must never appear in logs");
        }

        [TestCase(null, "tok")]
        [TestCase(new[] { "player.exe" }, "tok")]
        [TestCase(new[] { "player.exe", "-sf-ipc-port", "50123" }, null)]
        [TestCase(new[] { "player.exe", "-sf-ipc-port", "50123" }, "  ")]
        [TestCase(new[] { "player.exe", "-sf-ipc-port", "99999" }, "tok")]
        [TestCase(new[] { "player.exe", "-sf-ipc-port", "-1" }, "tok")]
        [TestCase(new[] { "player.exe", "-sf-ipc-port" }, "tok")]
        public void StandaloneWhenPortOrTokenMissingOrInvalid(string[] args, string token)
        {
            Assert.IsTrue(RuntimeArgs.Parse(args, token).IsStandalone);
        }

        [Test]
        public void ParsesPackageRoot()
        {
            var a = RuntimeArgs.Parse(new[] { "player.exe", "-sf-package-root", @"C:\cache\packages", "-sf-ipc-port", "50123" }, "tok");
            Assert.AreEqual(@"C:\cache\packages", a.PackageRoot);
            Assert.AreEqual(50123, a.Port);
        }

        [TestCase(new[] { "player.exe", "-sf-ipc-port", "50123" }, "tok")]
        [TestCase(new[] { "player.exe", "-sf-package-root" }, "tok")]
        [TestCase(new[] { "player.exe", "-sf-package-root", "  " }, "tok")]
        public void PackageRootIsNullWhenMissing(string[] args, string token)
        {
            Assert.IsNull(RuntimeArgs.Parse(args, token).PackageRoot);
        }

        [Test]
        public void FirstPackageRootWins()
        {
            var a = RuntimeArgs.Parse(new[] { "p.exe", "-sf-package-root", "/a", "-sf-package-root", "/b" }, "tok");
            Assert.AreEqual("/a", a.PackageRoot);
        }
    }

    public class MessageSerialisationTests
    {
        [Test]
        public void HelloIsFirstFrameShape()
        {
            string json = OutFrames.Hello(1, "t\"ok");
            var m = JsonRaw.ParseObject(json);
            Assert.AreEqual("hello", JsonRaw.Unquote(m["type"]));
            Assert.AreEqual("1", m["seq"]);
            Assert.AreEqual("t\"ok", JsonRaw.Unquote(m["token"]));
            Assert.AreEqual("1", m["protocol"]);
            Assert.AreEqual(RuntimeInfo.Version, JsonRaw.Unquote(m["runtimeVersion"]));
        }

        [Test]
        public void EventEmbedsDataRawAndOnOneLine()
        {
            string json = OutFrames.Event(7, 1500, "file.inserted", "{\n  \"depthMm\": 12.5, \"tags\": [\"a\", {\"b\": null}]\n}");
            Assert.IsFalse(json.Contains("\n"));
            var m = JsonRaw.ParseObject(json);
            Assert.AreEqual("1500", m["t"]);
            var data = JsonRaw.ParseObject(m["data"]);
            Assert.AreEqual("12.5", data["depthMm"]);
            Assert.AreEqual("[\"a\", {\"b\": null}]", data["tags"]);
        }

        [Test]
        public void MalformedDataBecomesEmptyObject()
        {
            var m = JsonRaw.ParseObject(OutFrames.Checkpoint(3, "{broken"));
            Assert.AreEqual("{}", m["state"]);
            m = JsonRaw.ParseObject(OutFrames.Ended(4, true, null));
            Assert.AreEqual("completed", JsonRaw.Unquote(m["status"]));
            Assert.AreEqual("{}", m["summary"]);
        }

        [Test]
        public void StringsAreEscaped()
        {
            string json = OutFrames.Error(2, "x", "line1\nline2\t\"q\" \\ \u0001", true);
            Assert.IsFalse(json.Contains("\n"));
            var m = JsonRaw.ParseObject(json);
            Assert.AreEqual("line1\nline2\t\"q\" \\ \u0001", JsonRaw.Unquote(m["message"]));
            Assert.AreEqual("true", m["fatal"]);
        }

        [Test]
        public void ParsesWelcome()
        {
            const string line = "{\"type\":\"welcome\",\"seq\":1,\"sessionId\":\"s-1\"," +
                "\"simulation\":{\"id\":\"endo.molar\",\"version\":\"1.2.0\",\"packageDir\":\"C:\\\\cache\\\\p\",\"entry\":{\"kind\":\"gltf\",\"path\":\"m.glb\"}}," +
                "\"resumeFrom\":{\"step\":3,\"s\":\"}\"},\"settings\":{\"quality\":\"high\",\"locale\":\"en-GB\",\"reducedMotion\":true}}";
            var msg = InMessage.Parse(line);
            Assert.AreEqual("welcome", msg.Type);
            Assert.AreEqual(1, msg.Seq);
            var w = WelcomeMessage.From(msg);
            Assert.AreEqual("s-1", w.SessionId);
            Assert.AreEqual("endo.molar", w.Simulation.id);
            Assert.AreEqual("C:\\cache\\p", w.Simulation.packageDir);
            Assert.AreEqual("{\"step\":3,\"s\":\"}\"}", w.ResumeFrom);
            Assert.IsTrue(w.Settings.reducedMotion);
        }

        [Test]
        public void WelcomeWithNullResumeFromIsFreshStart()
        {
            var w = WelcomeMessage.From(InMessage.Parse("{\"type\":\"welcome\",\"seq\":1,\"resumeFrom\":null,\"simulation\":null,\"settings\":null}"));
            Assert.IsNull(w.ResumeFrom);
            Assert.IsNull(w.Simulation);
            Assert.IsFalse(w.Settings.reducedMotion);
        }

        [TestCase("")]
        [TestCase("not json")]
        [TestCase("{\"type\":")]
        [TestCase("{\"type\":\"ping\"} trailing")]
        [TestCase("{\"seq\":1}")]
        [TestCase("[1,2]")]
        // S4-03: bad escapes used to throw on the reader thread (killing it silently); invalid nested JSON used to pass.
        [TestCase("{\"type\":\"\\u12\"}")]
        [TestCase("{\"type\":\"\\uZZZZ\"}")]
        [TestCase("{\"type\":\"\\q\"}")]
        [TestCase("{\"type\":\"a\u0001\"}")]
        [TestCase("{\"type\":\"ping\",\"x\":{]}")]
        [TestCase("{\"type\":\"ping\",\"x\":[1}]}")]
        [TestCase("{\"type\":\"ping\",\"x\":nope}")]
        [TestCase("{\"type\":\"ping\",\"x\":01}")]
        [TestCase("{\"type\":\"ping\",\"x\":[1,]}")]
        [TestCase("{\"type\":\"ping\",\"x\":{\"a\"}}")]
        public void RejectsMalformedFrames(string line)
        {
            Assert.IsNull(InMessage.Parse(line));
        }

        [Test]
        public void AcceptsValidNestedValues()
        {
            var m = InMessage.Parse("{\"type\":\"ping\",\"x\":{\"a\":[1,-2.5e3,true,false,null,\"s\\u00e9\\/\"],\"b\":{}},\"y\":[]}");
            Assert.AreEqual("ping", m.Type);
            Assert.AreEqual("{\"a\":[1,-2.5e3,true,false,null,\"s\\u00e9\\/\"],\"b\":{}}", m.Raw("x"));
        }

        [Test]
        public void RejectsDeepNestingWithoutStackOverflow()
        {
            string deep = new string('[', 100000) + new string(']', 100000);
            Assert.IsNull(InMessage.Parse("{\"type\":\"ping\",\"x\":" + deep + "}"));
            string ok = new string('[', 32) + new string(']', 32);
            Assert.AreEqual(ok, InMessage.Parse("{\"type\":\"ping\",\"x\":" + ok + "}").Raw("x"));
        }
    }

    // S4-04: a peer that floods frames (or stops reading) must not grow memory without bound.
    public class IpcClientQueueTests
    {
        static System.Net.Sockets.TcpListener Listen()
        {
            var l = new System.Net.Sockets.TcpListener(System.Net.IPAddress.Loopback, 0);
            l.Start();
            return l;
        }

        static bool WaitDisconnected(IpcClient c)
        {
            for (int i = 0; i < 200 && c.IsConnected; i++) System.Threading.Thread.Sleep(25);
            return !c.IsConnected;
        }

        [Test]
        public void FloodOfUnpumpedFramesDropsTheConnection()
        {
            var l = Listen();
            using (var c = new IpcClient(((System.Net.IPEndPoint)l.LocalEndpoint).Port, "tok"))
            {
                c.Connect();
                using (var peer = l.AcceptTcpClient())
                {
                    var s = peer.GetStream();
                    byte[] frame = Encoding.UTF8.GetBytes("{\"type\":\"ping\",\"seq\":1}\n");
                    try { for (int i = 0; i < 20000 && c.IsConnected; i++) s.Write(frame, 0, frame.Length); }
                    catch (IOException) { /* client hung up: expected */ }
                    Assert.IsTrue(WaitDisconnected(c), "client kept queueing frames that Pump never drained");
                }
            }
            l.Stop();
        }

        [Test]
        public void PeerThatNeverReadsDropsTheConnection()
        {
            var l = Listen();
            using (var c = new IpcClient(((System.Net.IPEndPoint)l.LocalEndpoint).Port, "tok"))
            {
                c.Connect();
                using (var peer = l.AcceptTcpClient())
                {
                    string big = "{\"type\":\"event\",\"pad\":\"" + new string('x', 64 * 1024) + "\"}";
                    for (int i = 0; i < 3000 && c.IsConnected; i++) c.Send(_ => big);
                    Assert.IsTrue(WaitDisconnected(c), "outgoing queue grew without bound");
                }
            }
            l.Stop();
        }
    }
}
