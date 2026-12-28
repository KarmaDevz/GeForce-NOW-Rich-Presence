using System;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Windows.Forms;

internal static class Program
{
    [DllImport("shell32.dll", SetLastError = true)]
    private static extern int SetCurrentProcessExplicitAppUserModelID([MarshalAs(UnmanagedType.LPWStr)] string AppID);

    [STAThread]
    private static void Main(string[] args)
    {
        try
        {
            SetCurrentProcessExplicitAppUserModelID("NVIDIA.GeForceNOW");
        }
        catch
        {
            // Ignore on unsupported environments
        }

        string title = "GeForce NOW Game";
        for (int i = 0; i < args.Length; i++)
        {
            if (string.Equals(args[i], "--title", StringComparison.OrdinalIgnoreCase) && i + 1 < args.Length)
            {
                title = args[i + 1];
                break;
            }
        }

        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);

        using (var form = new Form())
        {
            form.Text = title;
            form.FormBorderStyle = FormBorderStyle.FixedSingle;
            form.MaximizeBox = false;
            form.ClientSize = new Size(340, 110);
            form.StartPosition = FormStartPosition.CenterScreen;
            form.WindowState = FormWindowState.Minimized;
            form.ShowInTaskbar = true;

            var label = new Label();
            label.Text = title + "\n(GeForce NOW Rich Presence / Discord Quest)";
            label.Dock = DockStyle.Fill;
            label.TextAlign = ContentAlignment.MiddleCenter;
            form.Controls.Add(label);

            Application.Run(form);
        }
    }
}
