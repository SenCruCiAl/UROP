using NUnit.Framework;
using SurgiFlow.Runtime.Ipc;

namespace SurgiFlow.Runtime.Tests
{
    // BUG-004: elapsed time must survive crash recovery.
    public class SessionCheckpointTests
    {
        [Test]
        public void RoundTripRestoresElapsedAndModuleState()
        {
            string state = SessionCheckpoint.Wrap(123456, "{\"step\":3,\"s\":\"}\"}");
            Assert.AreEqual("{\"step\":3,\"s\":\"}\"}", SessionCheckpoint.Unwrap(state, out long elapsed));
            Assert.AreEqual(123456, elapsed);
        }

        [Test]
        public void SurvivesTheCheckpointFrameAndWelcome()
        {
            string frame = OutFrames.Checkpoint(5, SessionCheckpoint.Wrap(90000, "{\"step\":7}"));
            string state = JsonRaw.ParseObject(frame)["state"];
            var w = WelcomeMessage.From(InMessage.Parse("{\"type\":\"welcome\",\"seq\":1,\"resumeFrom\":" + state + ",\"simulation\":null,\"settings\":null}"));
            Assert.AreEqual("{\"step\":7}", SessionCheckpoint.Unwrap(w.ResumeFrom, out long elapsed));
            Assert.AreEqual(90000, elapsed);
        }

        [Test]
        public void NullOrMalformedModuleStateKeepsElapsed()
        {
            Assert.IsNull(SessionCheckpoint.Unwrap(SessionCheckpoint.Wrap(4000, null), out long a));
            Assert.AreEqual(4000, a);
            Assert.IsNull(SessionCheckpoint.Unwrap(SessionCheckpoint.Wrap(5000, "{broken"), out long b));
            Assert.AreEqual(5000, b);
            // S4-03: structurally invalid JSON that the old bracket counter accepted must not reach the frame.
            Assert.IsNull(SessionCheckpoint.Unwrap(SessionCheckpoint.Wrap(6000, "{\"a\":{]}"), out long c));
            Assert.AreEqual(6000, c);
        }

        [TestCase("{\"step\":3}")]
        [TestCase("{\"elapsedMs\":500,\"step\":3}")]
        [TestCase("{\"elapsedMs\":500,\"module\":{},\"extra\":1}")]
        [TestCase("{\"elapsedMs\":\"x\",\"module\":{}}")]
        public void LegacyStateIsModuleStateWithElapsedZero(string legacy)
        {
            Assert.AreEqual(legacy, SessionCheckpoint.Unwrap(legacy, out long elapsed));
            Assert.AreEqual(0, elapsed);
        }

        [Test]
        public void NegativeElapsedClampsToZero()
        {
            SessionCheckpoint.Unwrap("{\"elapsedMs\":-9,\"module\":null}", out long elapsed);
            Assert.AreEqual(0, elapsed);
        }
    }
}
