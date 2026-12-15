// RuntimeArgs.cs
// How the desktop shell tells the player where to connect (Code/contracts/README.md section 1).
// Port and package root come from the command line; the token only ever comes from the environment, never argv, never logged.
using System;
using System.Globalization;

namespace SurgiFlow.Runtime.Ipc
{
    public sealed class RuntimeArgs
    {
        public const string PortFlag = "-sf-ipc-port";
        public const string PackageRootFlag = "-sf-package-root";
        public const string TokenEnvVar = "SURGIFLOW_IPC_TOKEN";

        public int Port { get; private set; }
        public string Token { get; private set; }
        /// <summary>The shell's installed-packages folder; every welcome packageDir must be strictly inside it (S4-12). Null if not given.</summary>
        public string PackageRoot { get; private set; }

        /// <summary>No shell to talk to: Editor play mode or a player started by hand. The sim runs locally.</summary>
        public bool IsStandalone => Port == 0 || string.IsNullOrEmpty(Token);

        public static RuntimeArgs FromEnvironment() =>
            Parse(Environment.GetCommandLineArgs(), Environment.GetEnvironmentVariable(TokenEnvVar));

        public static RuntimeArgs Parse(string[] args, string token)
        {
            var result = new RuntimeArgs { Token = string.IsNullOrWhiteSpace(token) ? null : token.Trim() };
            if (args == null) return result;
            bool portSeen = false, rootSeen = false; // first occurrence wins, like before
            for (int i = 0; i < args.Length - 1; i++)
            {
                if (args[i] == PortFlag && !portSeen)
                {
                    portSeen = true;
                    if (int.TryParse(args[i + 1], NumberStyles.None, CultureInfo.InvariantCulture, out int p) && p > 0 && p <= 65535)
                        result.Port = p;
                }
                else if (args[i] == PackageRootFlag && !rootSeen)
                {
                    rootSeen = true;
                    if (!string.IsNullOrWhiteSpace(args[i + 1])) result.PackageRoot = args[i + 1];
                }
            }
            return result;
        }

        // Deliberately omits the token.
        public override string ToString() => IsStandalone ? "standalone" : "ipc port " + Port;
    }
}
