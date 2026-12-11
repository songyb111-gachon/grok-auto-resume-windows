// Grok Auto Resume - placeholder bars (a "skeleton") where content will appear while a Dashboard page waits for its data.

using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace GrokAutoResume
{
    /// A single pending read whose result some controls ("owners": a list, a value, a line) are waiting to show (v0.6.27,
    /// so that loading goes unnoticed). While it is pending, each owner paints flat placeholder bars where its content
    /// will go; nothing else about the control changes.
    ///
    /// The rules: a read answered within BusyHold.Milliseconds (150 ms, the window's threshold for showing that it is busy)
    /// shows no bars at all. A longer read shows bars with one soft band of light sweeping across them (Skeleton); when the
    /// data arrives the bars fade out over it in Motion.Duration. With reduced motion the bars are still and disappear at
    /// once.
    ///
    /// The 150 ms are counted only while an owner is actually on screen, so a read started while the window is being
    /// built and answered before it appears never shows bars. A one-shot timer counts the delay; the sweep and the fade
    /// share Skeleton's single timer, which runs only while bars are visible.
    internal sealed class SkeletonWait : IDisposable
    {
        private readonly List<Control> owners = new List<Control>();
        private readonly System.Diagnostics.Stopwatch waited = new System.Diagnostics.Stopwatch();
        private readonly System.Diagnostics.Stopwatch fading = new System.Diagnostics.Stopwatch();
        private Timer delay;
        private bool waiting, shown, fadingOut;

        internal SkeletonWait(params Control[] owners)
        {
            foreach (Control owner in owners) Add(owner);
        }

        /// Adds a control that shows this wait's bars; a control created while the wait is pending can join at any time.
        internal void Add(Control owner)
        {
            if (owner == null || owners.Contains(owner)) return;
            owners.Add(owner);
            owner.VisibleChanged += delegate { if (waiting && !shown) StartDelay(); Skeleton.Kick(); };
            owner.Disposed += delegate { owners.Remove(owner); };
            if (waiting) Repaint(owner);
        }

        internal IList<Control> Owners { get { return owners.AsReadOnly(); } }

        /// When this returns true no bars are shown: a layout audit or a picture rendered at a fixed scale lays out and
        /// draws the data it was given, never a pending read. Null means bars are never suppressed.
        internal Func<bool> Off;

        private bool Held { get { return Off != null && Off(); } }

        /// True between Begin and End, while the data has not arrived.
        internal bool Waiting { get { return waiting && !Held; } }

        /// True while bars are visible: after the delay while the read is pending, and during the fade-out.
        internal bool OnScreen
        {
            get
            {
                // Evaluated during an owner's paint, so it also catches up on state: a delay that expired while all owners
                // were hidden takes effect now, and a finished fade is cleared. Neither requests another paint.
                if (waiting && !shown)
                {
                    if (!waited.IsRunning) StartDelay();
                    else if (waited.ElapsedMilliseconds >= BusyHold.Milliseconds) Show(false);
                }
                if (fadingOut && fading.Elapsed.TotalMilliseconds >= Motion.Duration)
                {
                    fadingOut = false;
                    shown = false;
                    fading.Reset();
                }
                return shown && (waiting || fadingOut) && !Held;
            }
        }

        /// True while the bars fade out after End (motion allowed).
        internal bool Fading { get { return fadingOut; } }

        /// The bars' opacity: 1 while shown and pending, falling to 0 during the fade, 0 when not visible.
        internal double Strength
        {
            get
            {
                if (!OnScreen) return 0.0;
                if (!fadingOut) return 1.0;
                double t = fading.Elapsed.TotalMilliseconds / Math.Max(1, Motion.Duration);
                return t >= 1.0 ? 0.0 : 1.0 - Motion.Ease(t);
            }
        }

        /// Marks the read as started: nothing is shown for BusyHold.Milliseconds, then the bars appear.
        internal void Begin()
        {
            if (waiting) return;
            waiting = true;
            shown = false;
            fadingOut = false;
            fading.Reset();
            waited.Reset();
            StartDelay();
            Changed();
            RepaintAll();
        }

        private void Changed()
        {
            foreach (Control owner in owners.ToArray())
            {
                var face = owner as ISkeletonFace;
                if (face != null && !owner.IsDisposed) face.SkeletonChanged();
            }
        }

        /// Ends the delay now, as if its timer had fired: a read still pending shows its bars.
        internal void Lapse()
        {
            Show(true);
        }

        private void Show(bool repaint)
        {
            if (delay != null) delay.Stop();
            if (!waiting || shown) return;
            shown = true;
            Skeleton.Join(this);
            if (repaint) RepaintAll();
        }

        /// Marks the read as finished, successfully or not. Visible bars fade out when motion is allowed and vanish at once
        /// otherwise; a read that never showed bars shows nothing.
        internal void End()
        {
            if (delay != null) delay.Stop();
            if (!waiting) return;
            waiting = false;
            waited.Reset();
            if (shown && AnyAllowed())
            {
                fadingOut = true;
                fading.Restart();
                Skeleton.Join(this);
            }
            else
            {
                shown = false;
                fadingOut = false;
                Skeleton.Leave(this);
            }
            Changed();
            RepaintAll();
        }

        /// Called on each Skeleton tick: once the fade has run its course, clears the bars. True when it did.
        internal bool Settle()
        {
            if (!fadingOut || fading.Elapsed.TotalMilliseconds < Motion.Duration) return false;
            fadingOut = false;
            shown = false;
            fading.Reset();
            RepaintAll();
            return true;
        }

        /// True when some owner is on screen with motion allowed (Motion.Allowed), so the sweep and fade can be seen.
        internal bool AnyAllowed()
        {
            foreach (Control owner in owners)
                if (!owner.IsDisposed && Motion.Allowed(owner)) return true;
            return false;
        }

        /// True when some owner is on screen.
        internal bool AnyShown()
        {
            foreach (Control owner in owners)
                if (!owner.IsDisposed && owner.IsHandleCreated && owner.Visible && Soft.Shown(owner)) return true;
            return false;
        }

        private void StartDelay()
        {
            if (!waiting || shown || !AnyShown()) return;
            if (!waited.IsRunning) waited.Start();
            if (delay == null)
            {
                delay = new Timer();
                delay.Tick += delegate { Lapse(); };
            }
            int left = BusyHold.Milliseconds - (int)waited.ElapsedMilliseconds;
            if (left <= 0)
            {
                Lapse();
                return;
            }
            delay.Interval = left;
            delay.Start();
        }

        /// True while the one-shot delay timer is running.
        internal bool Delaying { get { return delay != null && delay.Enabled; } }

        internal void RepaintAll()
        {
            foreach (Control owner in owners.ToArray()) Repaint(owner);
        }

        private static void Repaint(Control owner)
        {
            if (owner.IsDisposed || !owner.IsHandleCreated) return;
            var face = owner as ISkeletonFace;
            Rectangle part = face == null ? Rectangle.Empty : face.SkeletonArea;
            if (face != null && part.IsEmpty) return;
            if (part.IsEmpty) owner.Invalidate();
            else owner.Invalidate(part);
        }

        public void Dispose()
        {
            if (delay != null) delay.Dispose();
            delay = null;
            waiting = shown = fadingOut = false;
            Skeleton.Leave(this);
        }
    }

    /// A control that draws placeholder bars. SkeletonArea limits each sweep repaint to the part holding the bars.
    internal interface ISkeletonFace
    {
        Rectangle SkeletonArea { get; }

        /// Called when the wait begins or ends, so anything sized by it (a value's width) is laid out again.
        void SkeletonChanged();
    }

    /// How the bars look, and the one timer that animates them (v0.6.27). A bar is filled one tone away from its
    /// background: the palette's well colour (Palette.Inset), or halfway to the hairline colour where the well is the
    /// background itself. Corners use Palette.RadiusSmall (at most half the bar's height); there is no shadow or border.
    /// One soft band of light crosses the whole window every PassMilliseconds with easing, from the other side in a
    /// mirrored window; it fades from the bar's tone to a lighter middle and back. In High Contrast the bars use the
    /// system's gray text colour and do not move (Soft.ReduceMotion).
    internal static class Skeleton
    {
        /// The time the band takes to cross the window once.
        internal const int PassMilliseconds = 1400;
        /// The frame interval: about 30 frames a second is enough for a slow, soft band.
        internal const int Interval = 33;
        /// How far the band's middle is mixed from the bar's tone toward the background.
        internal const double Glint = 0.55;

        private static readonly List<SkeletonWait> onScreen = new List<SkeletonWait>();
        private static readonly System.Diagnostics.Stopwatch clock = System.Diagnostics.Stopwatch.StartNew();
        private static Timer timer;

        /// True while the animation timer is running.
        internal static bool Running { get { return timer != null && timer.Enabled; } }

        /// The number of waits whose bars are visible or fading.
        internal static int Count { get { return onScreen.Count; } }

        /// The animation time in ms: the real clock, or the frame time of a picture being rendered (Transition.RenderMs).
        internal static double Now
        {
            get { return Transition.RenderMs >= 0 ? Transition.RenderMs : clock.Elapsed.TotalMilliseconds; }
        }

        internal static void Join(SkeletonWait wait)
        {
            if (!onScreen.Contains(wait)) onScreen.Add(wait);
            Kick();
        }

        internal static void Leave(SkeletonWait wait)
        {
            onScreen.Remove(wait);
            if (onScreen.Count == 0) Stop();
        }

        /// True when the band should sweep over `owner`: motion is allowed there and ambient motion is not paused.
        internal static bool Sweeps(Control owner)
        {
            return Motion.Allowed(owner) && !Motion.Ambient;
        }

        /// Starts the timer if some visible wait has an owner that animates (sweep or fade). Called from paints, and when
        /// bars appear or start fading.
        internal static void Kick()
        {
            if (Running || Transition.RenderMs != Transition.Live || !Needed()) return;
            if (timer == null)
            {
                timer = new Timer();
                timer.Interval = Interval;
                timer.Tick += delegate { Tick(); };
            }
            timer.Start();
        }

        private static void Stop()
        {
            if (timer != null) timer.Stop();
        }

        // True when some visible wait has an owner that is on screen and animating.
        private static bool Needed()
        {
            foreach (SkeletonWait wait in onScreen)
            {
                if (!wait.OnScreen) continue;
                foreach (Control owner in wait.Owners)
                    if (!owner.IsDisposed && (wait.Fading ? Motion.Allowed(owner) : Sweeps(owner))) return true;
            }
            return false;
        }

        /// One frame: finished fades are cleared, visible bars are repainted, and the timer stops when nothing visible is
        /// animating any more (hidden, minimized, reduced motion, or the data arrived).
        internal static void Tick()
        {
            foreach (SkeletonWait wait in onScreen.ToArray())
            {
                if (wait.Settle())
                {
                    onScreen.Remove(wait);
                    continue;
                }
                if (!wait.OnScreen)
                {
                    // It ended between two frames (noticed during a paint): repaint its owners once more without bars.
                    onScreen.Remove(wait);
                    wait.RepaintAll();
                    continue;
                }
                if (wait.AnyAllowed()) wait.RepaintAll();
            }
            if (!Needed()) Stop();
        }

        /// The bar fill colour on `ground`.
        internal static Color Tone(Color ground)
        {
            if (Palette.Contrast) return SystemColors.GrayText;
            Color well = Palette.Inset;
            if (well.ToArgb() != ground.ToArgb()) return well;
            return Soft.Mix(ground, Palette.Line, 0.5);
        }

        /// The band's colour at its centre, over bars of `tone` on `ground`.
        internal static Color Band(Color tone, Color ground)
        {
            return Soft.Mix(tone, ground, Glint);
        }

        /// The band's current centre (screen x) and half width for `owner`'s window. Each pass starts before one edge of the
        /// window and ends past the other, eased; a mirrored window runs right to left.
        internal static void BandAt(Control owner, out float middle, out float half)
        {
            Form form = owner.FindForm();
            Rectangle room = form != null && form.IsHandleCreated ? form.RectangleToScreen(form.ClientRectangle)
                           : owner.RectangleToScreen(owner.ClientRectangle);
            half = Math.Max(Soft.PxF(80), room.Width * 0.15f);
            double t = (Now % PassMilliseconds) / PassMilliseconds;
            double eased = t * t * (3 - 2 * t);
            float travel = room.Width + 4 * half;
            float along = (float)(eased * travel) - 2 * half;
            middle = Mirrored(owner) ? room.Right - along : room.Left + along;
        }

        /// True when `owner`'s window is mirrored. The form is asked rather than the control, because a list is never
        /// mirrored by Windows itself (SoftListHost).
        internal static bool Mirrored(Control owner)
        {
            Form form = owner.FindForm();
            return Mirror.Of(form ?? owner);
        }

        /// Paints one bar (`bar`, in `owner`'s coordinates) on `ground` at `strength` (1 when fully shown, lower while
        /// fading), with the band over it while it sweeps; with reduced motion only the plain bar is drawn.
        internal static void PaintBar(Graphics g, Control owner, RectangleF bar, Color ground, double strength)
        {
            if (strength <= 0.0 || bar.Width <= 0 || bar.Height <= 0) return;
            // A bar is being painted, so make sure the timer runs: a band that is elsewhere now will still cross it.
            Kick();
            Color tone = Tone(ground);
            Color band = Band(tone, ground);
            if (strength < 1.0)
            {
                tone = Soft.Mix(ground, tone, strength);
                band = Soft.Mix(ground, band, strength);
            }
            float radius = Math.Min(bar.Height / 2f, Soft.PxF(Palette.RadiusSmall));
            SmoothingMode smoothing = g.SmoothingMode;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            try
            {
                using (GraphicsPath path = Soft.Rounded(bar, radius))
                {
                    g.FillPath(Soft.Fill(tone), path);
                    if (!Sweeps(owner) || Palette.Contrast) return;
                    float middle, half;
                    BandAt(owner, out middle, out half);
                    float at = middle - owner.PointToScreen(Point.Empty).X;
                    var lit = new RectangleF(at - half, bar.Top, 2 * half, bar.Height);
                    RectangleF over = RectangleF.Intersect(lit, bar);
                    if (over.Width <= 0) return;
                    using (var brush = new LinearGradientBrush(new RectangleF(lit.X - 1, lit.Y, lit.Width + 2, lit.Height),
                                                               tone, tone, LinearGradientMode.Horizontal))
                    {
                        var blend = new ColorBlend(3);
                        blend.Colors = new[] { tone, band, tone };
                        // Set element by element: a constant array initializer would add a compiler-generated type with a
                        // random name, and the release build must stay reproducible (normalize_pe).
                        var positions = new float[3];
                        positions[1] = 0.5f;
                        positions[2] = 1f;
                        blend.Positions = positions;
                        brush.InterpolationColors = blend;
                        Region clip = g.Clip;
                        try
                        {
                            g.SetClip(path, CombineMode.Intersect);
                            g.FillRectangle(brush, over);
                        }
                        finally
                        {
                            g.Clip = clip;
                            clip.Dispose();
                        }
                    }
                }
            }
            finally { g.SmoothingMode = smoothing; }
        }

        /// The bar height for text in `font`: about 60% of its line height.
        internal static int BarHeight(Font font)
        {
            return Math.Max(Soft.Px(6), (int)Math.Round(font.GetHeight() * 0.6));
        }

        /// The fraction of a cell's width a bar takes at (`row`, `column`). The fractions vary, so the rows look like text of
        /// different lengths rather than a grid, and they are the same on every paint.
        internal static double Share(int row, int column)
        {
            // A switch instead of a constant array, for the same reproducibility reason as above (normalize_pe).
            switch ((row * 3 + column * 2) % 7)
            {
                case 0: return 0.78;
                case 1: return 0.52;
                case 2: return 0.66;
                case 3: return 0.44;
                case 4: return 0.6;
                case 5: return 0.7;
                default: return 0.48;
            }
        }
    }
}
