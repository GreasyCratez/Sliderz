// Sound and behaviour checks for GreasyCratez Sliderz. It runs the real plugin class.
//   probe --parts | --part N | (tools/probe.py runs all) | --level I N | --wav DIR I N
#include "mpc_plugin.h"
#define GC_PLUGIN_ENTRY(x)
#include "../src/Sliderz.cpp"

#include <algorithm>
#include <chrono>
#include <complex>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <functional>
#include <memory>
#include <string>
#include <vector>

using mpc::MidiEvent;
typedef std::vector<float> Buf;

struct Rig
{
    std::unique_ptr<Sliderz> p{new Sliderz()};
    int block = 128; double sr = 44100;
    std::vector<MidiEvent> q; Buf L, R;
    bool playing = false; double ppq = 0;
    Rig(double rate = 44100) : sr(rate) { p->prepare(sr, 512); }
    void prog(int i) { p->setProgram(i); p->reset(); }
    void put(int i, float v) { p->set(i, v); }
    void dry() { put(k_revl, 0); put(k_revr, 0); put(k_echo, 0); put(k_chor, 0); put(k_drift, 0); }
    // one oscillator, filter open, plain envelope
    void plain(bool small = false)
    {
        put(k_machine, small ? 1 : 0); dry();
        put(k_m1, 100); put(k_m2, 0); put(k_m3, 0); put(k_mn, 0); put(k_mring, 0);
        put(k_cutoff, 16000); put(k_kbd, 0); put(k_eamt, 0); put(k_reso, 0); put(k_f2, 0); put(k_f3, 0);
        put(k_att, 5); put(k_dec, 100); put(k_sus, 100); put(k_rel, 30); put(k_drive, 0);
    }
    void send(MidiEvent e) { e.sampleOffset = 0; q.push_back(e); }
    void on(int n, int v = 100) { send(MidiEvent::noteOn(0, n, v)); }
    void off(int n) { send(MidiEvent::noteOff(0, n)); }
    void cc(int n, int v) { send(MidiEvent::cc(0, n, v)); }
    void run(double sec) { runN((long)(sec * sr)); }
    void runN(long n)
    {
        while (n > 0)
        {
            const int k = (int)std::min<long>(n, block);
            const size_t at = L.size(); L.resize(at + (size_t)k); R.resize(at + (size_t)k);
            float* o[2] = {&L[at], &R[at]};
            mpc::ProcessContext c; c.outputs = o; c.numOutputs = 2; c.numFrames = k; c.sampleRate = sr;
            c.midi = q.data(); c.numMidiEvents = (int)q.size();
            c.transport.bpm = 120; c.transport.tempoValid = true; c.transport.playing = playing;
            c.transport.ppqValid = playing; c.transport.ppqPos = ppq;
            p->process(c); q.clear(); n -= k; ppq += k / sr * 2.0;
        }
    }
    void clear() { L.clear(); R.clear(); }
};

static double rms(const Buf& b, size_t a = 0, size_t e = (size_t)-1)
{ e = std::min(e, b.size()); double s = 0; for (size_t i = a; i < e; ++i) s += (double)b[i] * b[i]; return std::sqrt(s / (double)std::max<size_t>(1, e - a)); }
static double peak(const Buf& b) { double m = 0; for (float x : b) m = std::max(m, (double)std::fabs(x)); return m; }
static double db(double x) { return 20 * std::log10(std::max(1e-9, x)); }
static bool finite(const Buf& b) { for (float x : b) if (!std::isfinite(x)) return false; return true; }
static bool same(const Buf& a, const Buf& b) { return a.size() == b.size() && !std::memcmp(a.data(), b.data(), a.size() * sizeof(float)); }

static void fft(std::vector<std::complex<double>>& a)
{
    const size_t n = a.size();
    for (size_t i = 1, j = 0; i < n; ++i)
    {
        size_t bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) std::swap(a[i], a[j]);
    }
    for (size_t len = 2; len <= n; len <<= 1)
    {
        const std::complex<double> w = std::polar(1.0, -2 * M_PI / (double)len);
        for (size_t i = 0; i < n; i += len)
        {
            std::complex<double> c = 1;
            for (size_t k = 0; k < len / 2; ++k)
            {
                const auto u = a[i + k], v = a[i + k + len / 2] * c;
                a[i + k] = u + v; a[i + k + len / 2] = u - v; c *= w;
            }
        }
    }
}
static std::vector<double> spectrum(const Buf& b, size_t at, size_t n = 32768)     // Blackman-Harris; 1.0 = full-scale sine
{
    std::vector<std::complex<double>> a(n);
    for (size_t i = 0; i < n; ++i)
    {
        const double t = 2 * M_PI * (double)i / (double)n;
        const double w = 0.35875 - 0.48829 * std::cos(t) + 0.14128 * std::cos(2 * t) - 0.01168 * std::cos(3 * t);
        a[i] = (at + i < b.size() ? b[at + i] : 0.0f) * w;
    }
    fft(a);
    std::vector<double> m(n / 2);
    for (size_t i = 0; i < n / 2; ++i) m[i] = std::abs(a[i]) / (0.35875 * (double)n * 0.5);
    return m;
}
static double peakNear(const std::vector<double>& s, double hz, double sr = 44100, double width = 8)
{
    const double bin = sr / (double)(s.size() * 2);
    double m = 0;
    for (long i = std::max(1L, (long)((hz - width) / bin)); i <= (long)((hz + width) / bin) && i < (long)s.size(); ++i) m = std::max(m, s[(size_t)i]);
    return m;
}
static double strongest(const std::vector<double>& s, double sr = 44100, double from = 15, double to = 21000)
{
    const double bin = sr / (double)(s.size() * 2);
    size_t best = 1;
    for (size_t i = (size_t)(from / bin) + 1; i + 1 < s.size() && i * bin < to; ++i) if (s[i] > s[best]) best = i;
    const double a = std::log(s[best - 1] + 1e-20), b = std::log(s[best] + 1e-20), c = std::log(s[best + 1] + 1e-20);
    return ((double)best + 0.5 * (a - c) / (a - 2 * b + c)) * bin;
}
static double bandPower(const std::vector<double>& s, double lo, double hi, double sr = 44100)
{
    const double bin = sr / (double)(s.size() * 2); double p = 0;
    for (size_t i = (size_t)(lo / bin); i < s.size() && i * bin < hi; ++i) p += s[i] * s[i];
    return p;
}

static int fails = 0;
static void check(bool ok, const char* what, double a = 0, double b = 0)
{
    std::printf("%s  %s  [%.4g, %.4g]\n", ok ? "PASS" : "FAIL", what, a, b);
    if (!ok) ++fails;
}
#define C(x) check(x, #x)

static double cents(double f, double want) { return 1200 * std::log2(f / want); }

// held note -> strongest partial
static double pitchOf(Rig& r, int note, double secs = 1.2)
{
    r.clear(); r.on(note); r.run(secs);
    const auto s = spectrum(r.L, r.L.size() - 32768);
    r.off(note); r.run(0.3);
    return strongest(s);
}

static void partPitch()
{
    for (int small = 0; small < 2; ++small)
    {
        double worst = 0;
        for (int note : {33, 45, 57, 69, 81})
        {
            Rig r; r.plain(small != 0);
            const double want = 440 * std::pow(2.0, (note - 69) / 12.0);
            worst = std::max(worst, std::fabs(cents(pitchOf(r, note), want)));
        }
        check(worst < 3.0, small ? "SMALL VCO1 pitch, notes 33-81, worst cents" : "BIG VCO1 pitch, notes 33-81, worst cents", worst);
    }
    { Rig r; r.plain(); r.put(k_m1, 0); r.put(k_m2, 100); C(std::fabs(cents(pitchOf(r, 69), 440)) < 3); }
    { Rig r; r.plain(); r.put(k_m1, 0); r.put(k_m3, 100); r.put(k_c3, 0); C(std::fabs(cents(pitchOf(r, 69), 440)) < 3); }
    { Rig r; r.plain(); r.put(k_c1, 7); r.put(k_octave, 3); C(std::fabs(cents(pitchOf(r, 57), 220 * 2 * std::pow(2.0, 7 / 12.0))) < 3); }
    for (double sr : {48000.0, 96000.0})
    {
        Rig r(sr); r.plain(); r.on(69); r.run(1.6);
        const auto s = spectrum(r.L, r.L.size() - 65536, 65536);
        check(std::fabs(cents(strongest(s, sr), 440)) < 3, "A4 at another sample rate", sr, strongest(s, sr));
    }
    // drift: small and bounded
    { Rig r; r.plain(); r.put(k_drift, 100); double lo = 1e9, hi = 0; r.on(69);
      for (int i = 0; i < 20; ++i) { r.clear(); r.run(1.0); const double f = strongest(spectrum(r.L, 0)); lo = std::min(lo, f); hi = std::max(hi, f); }
      check(cents(hi, lo) < 14 && cents(hi, lo) > 0.3, "drift at 100%: spread over 20 s, cents", cents(hi, lo)); }
    // low-frequency mode: VCO2 as a square LFO, rate from its coarse fader
    for (int small = 0; small < 2; ++small)
    {
        Ctl c; Patch p{}; for (int i = 0; i < Count; ++i) p[(size_t)i] = descriptor(i).def;
        p[k_machine] = (float)small; p[k_c1] = -36; p[k_f1] = 0; derive(p, 44100, c);
        const double lo = c.lfHz1; p[k_c1] = 36; derive(p, 44100, c);
        check(std::fabs(lo - (small ? 0.2 : 0.03)) < 0.002 && std::fabs(c.lfHz1 - (small ? 20 : 30)) < 0.05, "LF range ends, Hz", lo, c.lfHz1);
    }
    // pitch bend and wheel
    { Rig r; r.plain(); r.put(k_bend, 12); r.on(57); r.run(0.1); r.send(MidiEvent::cc(0, 123, 0));
      MidiEvent e; e.size = 3; e.data[0] = 0xE0; e.data[1] = 127; e.data[2] = 127; r.send(e); r.run(0.3);
      C(std::fabs(cents(pitchOf(r, 57), 440)) < 3); }
}

static void partSyncFmRing()
{
    { // sync: VCO2 a fifth and more up, output period is VCO1's
      Rig r; r.plain(); r.put(k_m1, 0); r.put(k_m2, 100); r.put(k_c2, 9); r.put(k_sync, 1);
      r.on(45); r.run(1.2); const auto s = spectrum(r.L, r.L.size() - 32768);
      check(peakNear(s, 110) > 0.02, "sync: the master's fundamental is there", db(peakNear(s, 110)));
      double off = 0; for (int h = 1; h < 30; ++h) off = std::max(off, peakNear(s, 110 * (h + 0.5), 44100, 6));
      check(db(off) < -55, "sync: nothing between the master's harmonics, dB", db(off)); }
    { // sync sweep: the loudest partial climbs as the slave is raised
      double last = 0; bool up = true;
      for (int c2 : {2, 9, 19, 31}) { Rig r; r.plain(); r.put(k_m1, 0); r.put(k_m2, 100); r.put(k_c2, (float)c2); r.put(k_sync, 1);
          r.on(45); r.run(1.0); const double f = strongest(spectrum(r.L, r.L.size() - 32768)); up = up && f > last; last = f; }
      check(up, "sync sweep: formant climbs, last Hz", last); }
    { // FM: VCO2 sine -> VCO1 (slot C) gives sidebands spaced by VCO2
      Rig r; r.plain(); r.put(k_c2, 19); r.put(k_fm1c, 45);
      r.on(57); r.run(1.2); const auto s = spectrum(r.L, r.L.size() - 32768);
      const double f1 = 220, f2 = 220 * std::pow(2.0, 19 / 12.0);
      Rig q; q.plain(); q.put(k_c2, 19); q.on(57); q.run(1.2); const auto s0 = spectrum(q.L, q.L.size() - 32768);
      check(db(peakNear(s, f2 - f1, 44100, 25)) - db(peakNear(s0, f2 - f1, 44100, 25)) > 20, "FM sideband at f2-f1 rises, dB",
            db(peakNear(s, f2 - f1, 44100, 25)), db(peakNear(s0, f2 - f1, 44100, 25))); }
    { // ring (BIG): sine x sine = only sum and difference
      Rig r; r.plain(); r.put(k_m1, 0); r.put(k_mring, 100); r.put(k_c2, 7); r.put(k_c_ra, (float)s_VCO2Sine); r.put(k_c_rb, (float)s_VCO2Sine);
      r.on(69); r.run(1.2); auto s = spectrum(r.L, r.L.size() - 32768);
      const double f2 = 440 * std::pow(2.0, 7 / 12.0);
      check(db(peakNear(s, 2 * f2)) > -30 && db(peakNear(s, f2)) < db(peakNear(s, 2 * f2)) - 40, "ring of a sine with itself: only twice the pitch", db(peakNear(s, 2 * f2)), db(peakNear(s, f2))); }
    { // ring (SMALL): exclusive-or of two squares a fifth apart has no fundamentals
      Rig r; r.plain(true); r.put(k_m1, 0); r.put(k_snr, 1); r.put(k_mn, 100); r.put(k_c2, 7);
      r.on(57); r.run(1.2); auto s = spectrum(r.L, r.L.size() - 32768);
      const double f2 = 220 * std::pow(2.0, 7 / 12.0);
      check(db(peakNear(s, f2 - 220)) > db(peakNear(s, 220)) + 15, "XOR ring: difference tone over the fundamental, dB", db(peakNear(s, f2 - 220)), db(peakNear(s, 220))); }
    { // PWM from noise-free LFO (SMALL) moves the spectrum
      Rig r; r.plain(true); r.put(k_w1, 1); r.put(k_pw1, 50); r.on(45); r.run(1.0); const auto a = spectrum(r.L, r.L.size() - 32768);
      check(db(peakNear(a, 220)) < db(peakNear(a, 110)) - 35, "50 % pulse has no even harmonics, dB", db(peakNear(a, 220)), db(peakNear(a, 110)));
      Rig q; q.plain(true); q.put(k_w1, 1); q.put(k_pw1, 10); q.on(45); q.run(1.0); const auto b = spectrum(q.L, q.L.size() - 32768);
      check(db(peakNear(b, 220)) > db(peakNear(b, 110)) - 4, "10 % pulse has a strong second harmonic", db(peakNear(b, 220)), db(peakNear(b, 110))); }
    { // aliasing at C7: strongest tone that is not a harmonic
      for (int k = 0; k < 4; ++k)
      {
          Rig r; r.plain(k >= 2);
          if (k == 1) { r.put(k_m1, 0); r.put(k_m2, 100); r.put(k_c2, 9); r.put(k_sync, 1); }
          if (k == 3) { r.put(k_w1, 1); r.put(k_pw1, 20); }
          r.on(96); r.run(1.2); const auto s = spectrum(r.L, r.L.size() - 32768);
          const double f = 440 * std::pow(2.0, (96 - 69) / 12.0), bin = 44100.0 / 32768;
          double top = 0, worst = 0;
          for (size_t i = (size_t)(60 / bin); i * bin < 16000; ++i)
          {
              const double hz = (double)i * bin, h = std::round(hz / f);
              if (h >= 1 && std::fabs(hz - h * f) < 14) top = std::max(top, s[i]); else worst = std::max(worst, s[i]);
          }
          const char* n[4] = {"alias C7 BIG saw, dB under the tone", "alias C7 BIG synced saw", "alias C7 SMALL saw", "alias C7 SMALL 20 % pulse"};
          check(db(worst / top) < -45, n[k], db(worst / top));
      }
    }
    { // Poly 4 runs without oversampling: C6 and C7 saw, and its pitch
      for (int note : {84, 96})
      {
          Rig r; r.plain(); r.put(k_voices, 1); r.on(note); r.run(1.2); const auto s = spectrum(r.L, r.L.size() - 32768);
          const double f = 440 * std::pow(2.0, (note - 69) / 12.0), bin = 44100.0 / 32768;
          double top = 0, worst = 0;
          for (size_t i = (size_t)(60 / bin); i * bin < 16000; ++i)
          {
              const double hz = (double)i * bin, h = std::round(hz / f);
              if (h >= 1 && std::fabs(hz - h * f) < 14) top = std::max(top, s[i]); else worst = std::max(worst, s[i]);
          }
          check(db(worst / top) < -25, "alias in Poly 4 (C6, C7), dB under the tone", db(worst / top), note);
          check(std::fabs(cents(strongest(s), f)) < 3, "Poly 4 pitch, cents", cents(strongest(s), f), note);
      }
    }
}

// level (dB) of the noise through the filter in a band, filter settings given
static std::vector<double> noiseThrough(int small, int model, float cutoff, float reso)
{
    Rig r; r.plain(small != 0); r.put(k_m1, 0); r.put(k_mn, 45); r.put(small ? k_fsmall : k_fbig, (float)model);
    r.put(k_cutoff, cutoff); r.put(k_reso, reso); r.on(60); r.run(0.3); r.clear(); r.run(6.0);
    std::vector<double> sum(8192, 0.0);
    for (size_t at = 0; at + 16384 <= r.L.size(); at += 8192)
    {
        const auto s = spectrum(r.L, at, 16384);
        for (size_t i = 0; i < sum.size(); ++i) sum[i] += s[i] * s[i];
    }
    for (double& v : sum) v = std::sqrt(v);
    return sum;
}

static void partFilter()
{
    const char* name[5] = {"BIG early", "BIG late", "SMALL I", "SMALL II", "SMALL III"};
    for (int m = 0; m < 5; ++m)
    {
        const int small = m >= 2, model = small ? m - 2 : m;
        const auto open = noiseThrough(small, model, 16000, 0), low = noiseThrough(small, model, 500, 0);
        auto gain = [&](double f) { return 10 * std::log10(bandPower(low, f * 0.9, f * 1.1) / bandPower(open, f * 0.9, f * 1.1)); };
        const double slope = gain(2000) - gain(4000);
        std::printf("      %s: 500 Hz cutoff, gain at 100/500/1k/2k/4k = %.1f %.1f %.1f %.1f %.1f dB\n", name[m], gain(100), gain(500), gain(1000), gain(2000), gain(4000));
        check(m == 2 ? slope > 9 && slope < 14 : slope > 19 && slope < 27, "slope 2k-4k, dB/octave", slope, m);
        const auto res = noiseThrough(small, model, 1000, 60);
        const auto flat = noiseThrough(small, model, 1000, 0);
        const double bump = 10 * std::log10(bandPower(res, 850, 1150) / bandPower(flat, 850, 1150));
        check(bump > 4, "resonance 60 % raises the corner, dB", bump, m);
        // self-oscillation with nothing in the mixer
        double amp = 0, err = 0;
        for (float hz : {200.0f, 1000.0f, 4000.0f})
        {
            Rig r; r.plain(small != 0); r.put(k_m1, 0); r.put(small ? k_fsmall : k_fbig, (float)model); r.put(k_cutoff, hz); r.put(k_reso, 100);
            r.on(60); r.run(2.0);
            const auto s = spectrum(r.L, r.L.size() - 32768);
            const double f = strongest(s);
            err = std::max(err, std::fabs(cents(f, hz)));
            amp = amp == 0 ? rms(r.L, r.L.size() - 8000) : std::min(amp, rms(r.L, r.L.size() - 8000));
        }
        check(amp > 0.01, "self-oscillates at 100 %, quietest RMS", amp, m);
        check(err < 120, "self-oscillation follows the cutoff, worst cents", err, m);
        Rig r; r.plain(small != 0); r.put(k_m1, 0); r.put(small ? k_fsmall : k_fbig, (float)model); r.put(k_cutoff, 1000); r.put(k_reso, 45);
        r.on(60); r.run(2.0);
        check(rms(r.L, r.L.size() - 8000) < 0.01, "silent at 45 % resonance", rms(r.L, r.L.size() - 8000), m);
    }
    { // key tracking at 100 %: a self-oscillating filter plays in tune
      Rig r; r.plain(); r.put(k_m1, 0); r.put(k_reso, 100); r.put(k_kbd, 100); r.put(k_cutoff, 523.25f);
      const double a = pitchOf(r, 60, 2.0), b = pitchOf(r, 72, 2.0);
      check(std::fabs(cents(b, a) - 1200) < 40, "key track: one octave of keys, cents", cents(b, a)); }
    { // the late type tops out lower than the early one
      const auto a = noiseThrough(0, 0, 16000, 0), b = noiseThrough(0, 1, 16000, 0);
      const double d = 10 * std::log10(bandPower(b, 10000, 14000) / bandPower(a, 10000, 14000));
      check(d < -3, "late filter darker at 12 kHz than early, dB", d); }
    { // SMALL high-pass
      Rig r; r.plain(true); r.put(k_hpf, 2000); r.on(45); r.run(1); const auto s = spectrum(r.L, r.L.size() - 32768);
      Rig q; q.plain(true); q.on(45); q.run(1); const auto s0 = spectrum(q.L, q.L.size() - 32768);
      const double d = db(peakNear(s, 110)) - db(peakNear(s0, 110));
      check(d < -20 && d > -30, "high-pass 2 kHz on 110 Hz, dB (6 dB/octave)", d); }
}

static void partEnv()
{
    for (float ms : {5.0f, 100.0f, 1000.0f, 5000.0f})
    {
        Patch p{}; for (int i = 0; i < Count; ++i) p[(size_t)i] = descriptor(i).def;
        p[k_att] = ms; p[k_dec] = ms < 10 ? 10 : ms; p[k_rel] = ms < 15 ? 15 : ms; p[k_sus] = 50;
        Ctl c; derive(p, 44100, c);
        Env e; long n = 0; e.trigger(); while (e.v < 1.0f && n < 2000000) { e.run(true, c.att, c.dec, c.sus, c.rel); ++n; }
        const double a = (double)n / 88.2;
        n = 0; while (e.v > 0.5f + 0.5f * 0.02f && n < 4000000) { e.run(true, c.att, c.dec, c.sus, c.rel); ++n; }
        const double d = (double)n / 88.2;
        n = 0; while (e.v > 0.5f * 0.018f && n < 4000000) { e.run(false, c.att, c.dec, c.sus, c.rel); ++n; }
        const double r = (double)n / 88.2;
        check(std::fabs(a - ms) < ms * 0.05 + 0.1, "attack time, ms (set, measured)", ms, a);
        check(std::fabs(d - p[k_dec]) < p[k_dec] * 0.05 + 0.1, "decay to 2 % of the step, ms", p[k_dec], d);
        check(std::fabs(r - p[k_rel]) < p[k_rel] * 0.08 + 0.1, "release to 1.8 %, ms", p[k_rel], r);
    }
    { Rig r; r.plain(); r.put(k_att, 1000); r.on(69); r.run(0.25); const double a = rms(r.L, r.L.size() - 400); r.run(1.5); const double b = rms(r.L, r.L.size() - 400);
      check(a < 0.5 * b && a > 0.02 * b, "a 1 s attack is still rising after 250 ms (ratio)", a / b); }
    { Rig r; r.plain(); r.put(k_envx, 2); r.put(k_att, 500); r.on(69); r.run(0.6); const double a = rms(r.L, r.L.size() - 400); r.run(2.0); const double b = rms(r.L, r.L.size() - 400);
      check(a < 0.8 * b, "Env Time x3 lengthens the BIG ADSR", a / b); }
    { Rig r; r.plain(); r.put(k_egate, 1); r.put(k_lfo, 4); r.put(k_sus, 0); r.put(k_dec, 80); r.on(69); r.run(4.0);
      int hits = 0; double prev = 0; bool high = false;
      for (size_t i = 0; i + 256 < r.L.size(); i += 256) { const double v = rms(r.L, i, i + 256); if (!high && v > 0.08) { ++hits; high = true; } if (v < 0.03) high = false; prev = v; }
      (void)prev; check(hits >= 15 && hits <= 17, "ADSR gate Repeat at 4 Hz: notes in 4 s", hits); }
    { Rig r; r.plain(); r.run(0.5); check(peak(r.L) == 0.0, "no key: exact silence", peak(r.L)); r.on(60); r.run(0.5); r.off(60); r.run(9.0); r.clear(); r.run(0.5);
      check(peak(r.L) == 0.0, "long after release: exact silence", peak(r.L)); }
}

static void partKeys()
{
    // SMALL duophony: every order of pressing and releasing three keys
    const int notes[3] = {48, 55, 64};
    int perm[3] = {0, 1, 2}, bad = 0, cases = 0;
    std::vector<std::vector<int>> orders;
    do { orders.push_back({perm[0], perm[1], perm[2]}); } while (std::next_permutation(perm, perm + 3));
    for (const auto& up : orders)
        for (const auto& down : orders)
        {
            Rig r; r.plain(true); r.run(0.01);
            std::vector<int> held;
            auto verify = [&]()
            {
                ++cases;
                const Voice& v = r.p->v_[0];
                if (held.empty()) { if (v.gate) ++bad; return; }
                const int lo = *std::min_element(held.begin(), held.end()), hi = *std::max_element(held.begin(), held.end());
                if (!v.gate || v.key1 != (float)lo || v.key2 != (float)hi) ++bad;
            };
            for (int i : up) { r.on(notes[i]); held.push_back(notes[i]); r.run(0.005); verify(); }
            for (int i : down) { r.off(notes[i]); held.erase(std::find(held.begin(), held.end(), notes[i])); r.run(0.005); verify(); }
        }
    check(bad == 0, "duophonic: VCO1 lowest, VCO2 highest, every order (checks, wrong)", cases, bad);
    { // the two pitches are really heard
      Rig r; r.plain(true); r.put(k_m2, 100); r.on(57); r.on(64); r.run(1.2); const auto s = spectrum(r.L, r.L.size() - 32768);
      check(peakNear(s, 220) > 0.05 && peakNear(s, 329.63) > 0.05, "two keys, two pitches", db(peakNear(s, 220)), db(peakNear(s, 329.63))); }
    { // BIG priority
      for (int pr = 0; pr < 3; ++pr)
      {
          Rig r; r.plain(); r.put(k_prio, (float)pr); r.run(0.01); r.on(60); r.run(0.01); r.on(72); r.run(0.01); r.on(65); r.run(0.01);
          const float want[3] = {60, 72, 65};
          const Voice& v = r.p->v_[0];
          check(v.key1 == want[pr] && v.key2 == want[pr], "BIG priority low / high / last", pr, v.key1);
      } }
    { // Multi retriggers, Single does not
      for (int single = 0; single < 2; ++single)
      {
          Rig r; r.plain(); r.put(k_trig, (float)single); r.put(k_prio, 2); r.put(k_att, 5); r.put(k_dec, 100); r.put(k_sus, 20);
          r.on(60); r.run(0.6); r.on(64); r.run(0.02);
          const float v = r.p->v_[0].adsr.v;
          check(single ? v < 0.3f : v > 0.6f, single ? "Single: legato key does not retrigger" : "Multi: legato key retriggers", v);
      } }
    { Rig r; r.plain(); r.cc(64, 127); r.on(60); r.run(0.05); r.off(60); r.run(0.3); const bool held = r.p->v_[0].gate; r.cc(64, 0); r.run(0.05); C(held && !r.p->v_[0].gate); }
    { // Poly 4: four pitches, a fifth key steals the oldest, all release
      Rig r; r.plain(); r.put(k_voices, 1); r.on(57); r.on(61); r.on(64); r.on(68); r.run(1.2);
      const auto s = spectrum(r.L, r.L.size() - 32768);
      check(peakNear(s, 220) > 0.02 && peakNear(s, 277.18) > 0.02 && peakNear(s, 329.63) > 0.02 && peakNear(s, 415.3) > 0.02, "Poly 4 sounds four keys", db(peakNear(s, 415.3)));
      r.on(72); r.run(0.05); int n72 = 0, n57 = 0; for (const Voice& v : r.p->v_) { n72 += v.gate && v.note == 72; n57 += v.gate && v.note == 57; }
      C(n72 == 1 && n57 == 0);
      for (int n : {57, 61, 64, 68, 72}) r.off(n);
      r.run(1.0); bool any = false; for (const Voice& v : r.p->v_) any = any || v.gate; C(!any); }
    { // switching Poly / Mono and machine with keys held: nothing hangs
      Rig r; r.plain(); r.on(60); r.on(67); r.run(0.2);
      for (int k = 0; k < 6; ++k) { r.put(k_voices, (float)(k & 1)); r.put(k_machine, (float)((k >> 1) & 1)); r.run(0.05); }
      r.put(k_machine, 1); r.run(0.1); r.off(60); r.off(67); r.run(12.0); r.clear(); r.run(0.3);
      check(peak(r.L) < 1e-6, "no hung note after machine and voice switching", peak(r.L)); }
}

static void partSH()
{
    for (int small = 0; small < 2; ++small)
    {
        Rig r; r.plain(small != 0); r.block = 16; r.put(k_lfo, 10); r.on(60); r.run(0.1);
        float last = r.p->v_[0].hold; int steps = 0; long at = 0, prevAt = -1; double worst = 0;
        for (int i = 0; i < (int)(5 * 44100 / 16); ++i)
        {
            r.clear(); r.runN(16); at += 16;
            const float h = r.p->v_[0].hold;
            if (h != last) { ++steps; if (prevAt >= 0) worst = std::max(worst, std::fabs((double)(at - prevAt) - 4410.0)); prevAt = at; last = h; }
        }
        check(steps >= 49 && steps <= 51, "S&H at 10 Hz: steps in 5 s", steps, small);
        check(worst <= 16, "S&H steps evenly (worst error in samples)", worst, small);
    }
    { // synced to the song: 1/16 at 120 = 8 a second, the same after a jump
      Rig r; r.plain(); r.block = 16; r.playing = true; r.put(k_lsync, 6); r.on(60); r.run(0.1);
      float last = r.p->v_[0].hold; int steps = 0;
      for (int i = 0; i < (int)(4 * 44100 / 16); ++i) { r.clear(); r.runN(16); if (r.p->v_[0].hold != last) { ++steps; last = r.p->v_[0].hold; } }
      check(steps >= 31 && steps <= 33, "tempo sync 1/16 at 120 bpm: steps in 4 s", steps); }
    { // the steps move the pitch when S&H feeds FM
      Rig r; r.plain(); r.put(k_fm1a, 50); r.put(k_lfo, 4); r.on(57);
      double lo = 1e9, hi = 0; for (int i = 0; i < 12; ++i) { r.clear(); r.run(0.25); const double f = strongest(spectrum(r.L, 1000, 8192)); lo = std::min(lo, f); hi = std::max(hi, f); }
      check(cents(hi, lo) > 200, "S&H into VCO1 FM: pitch range, cents", cents(hi, lo)); }
    { Rig r; r.plain(true); r.put(k_shtrig, 1); r.put(k_lfo, 20); r.on(60); r.run(0.1); const float a = r.p->v_[0].hold; r.run(0.5); C(a == r.p->v_[0].hold); r.on(62); r.run(0.02); C(a != r.p->v_[0].hold); }
}

// a patch in which every destination is heard
static void wide(Rig& r)
{
    r.plain(); r.put(k_m1, 60); r.put(k_m2, 60); r.put(k_m3, 40); r.put(k_mn, 30); r.put(k_mring, 60);
    r.put(k_fm1a, 30); r.put(k_fm2a, 30); r.put(k_fm3a, 30); r.put(k_pwm2, 60); r.put(k_pw2, 30);
    r.put(k_cutoff, 900); r.put(k_reso, 30); r.put(k_eamt, 30); r.put(k_cv3, 30); r.put(k_vaar, 60); r.put(k_vaad, 40);
    r.put(k_lfo, 9); r.put(k_att, 30); r.put(k_dec, 300); r.put(k_sus, 60); r.put(k_aratt, 80); r.put(k_lag, 20); r.put(k_fm1b, 10);
}
static Buf play(Rig& r) { r.on(52, 90); r.run(0.6); r.on(64, 70); r.run(0.4); r.off(52); r.off(64); r.run(0.2); return r.L; }

static void partCords()
{
    Buf base; { Rig r; wide(r); base = play(r); }
    check(finite(base) && rms(base) > 0.02, "patch test bed sounds", rms(base));
    static const char* dn[DestCount] = {"fm1", "fm2", "pwm", "fm3", "ringA", "ringB", "vcf1", "vcf5", "cut2", "cut3", "vcaIn", "vcaCv", "shIn", "lagIn", "eSw"};
    int worstDest = -1, total = 0, silent = 0;
    for (int d = 0; d < DestCount; ++d)
    {
        // lag and the switch are only heard through a second cord
        auto bed = [&](Rig& r) { wide(r); if (d == d_lag) r.put(k_c_cv3, (float)s_Lag); if (d == d_esw) r.put(k_c_cv3, (float)s_ESwitch); };
        Buf ref; { Rig r; bed(r); ref = play(r); }
        { Rig r; bed(r); r.put(kCord0 + d, (float)kNormalled[d]); const Buf b = play(r); check(same(ref, b), dn[d], d, kNormalled[d]); }
        const int other = d == d_vacv ? (int)s_Clock : kNormalled[d] == s_VCO3Saw ? (int)s_Noise : d == d_vain ? (int)s_VCO1Saw : (int)s_VCO3Saw;
        Buf changed; { Rig r; bed(r); r.put(kCord0 + d, (float)other); changed = play(r); }
        double diff = 0; for (size_t i = 0; i < ref.size(); ++i) diff = std::max(diff, (double)std::fabs(ref[i] - changed[i]));
        if (diff < 0.01) { std::printf("      cord %s: no change (%g)\n", dn[d], diff); worstDest = d; }
        // plug and unplug returns to the built-in wiring
        { Rig r; bed(r); r.put(kCord0 + d, (float)other); r.run(0.05); r.put(kCord0 + d, 0); r.run(0.05); r.clear(); }
    }
    check(worstDest < 0, "every destination: another source changes the sound", worstDest);
    // every source into the cut-off changes something or is a legitimate zero
    for (int s = 1; s < SourceCount; ++s)
    {
        Rig r; wide(r); r.put(k_eamt, 0); r.put(k_c_cv2, (float)s);
        Rig q; wide(q); q.put(k_eamt, 0); q.put(k_c_cv2, (float)s); q.put(k_eamt, 60);
        r.cc(1, 100); q.cc(1, 100);
        const Buf a = play(r), b = play(q);
        double diff = 0; for (size_t i = 0; i < a.size(); ++i) diff = std::max(diff, (double)std::fabs(a[i] - b[i]));
        ++total; if (diff < 0.003) { ++silent; std::printf("      source %d silent\n", s); }
        if (!finite(b)) check(false, "finite with source", s);
    }
    check(silent == 0, "every source moves the cut-off (sources, dead)", total, silent);
    { // touch: tap plugs, second tap unplugs, other source replaces
      Rig r; r.run(0.05); r.run(1.2);
      r.put(k_psrc, (float)s_VCO3Saw); r.put(k_tap, 1); r.run(0.05); C(r.p->getInt(k_c_fm1) == s_VCO3Saw && r.p->getInt(k_tap) == 0);
      r.put(k_tap, 1); r.run(0.05); C(r.p->getInt(k_c_fm1) == 0);
      r.put(k_tap, 9); r.run(0.05); r.put(k_psrc, (float)s_Noise); r.put(k_tap, 9); r.run(0.05); C(r.p->getInt(k_c_cv2) == s_Noise); }
}

static void partState()
{
    Rig a; wide(a);
    for (int i = 0; i < 9; ++i) a.put(kCord0 + i, (float)(1 + (i * 5) % 20));
    a.put(k_machine, 0);
    void* chunk = nullptr;
    std::vector<uint8_t> extra;
    std::vector<float> vals; for (int i = 0; i < Count; ++i) vals.push_back(a.p->getNormalised(i));
    (void)chunk; (void)extra;
    Rig b; for (int i = 0; i < Count; ++i) b.p->setNormalised(i, vals[(size_t)i]);
    int wrong = 0; for (int i = 0; i < Count; ++i) wrong += b.p->get(i) != a.p->get(i);
    a.run(0.01); b.run(0.01); a.clear(); b.clear(); b.p->reset(); a.p->reset();
    const Buf x = play(a), y = play(b);
    check(wrong == 0 && same(x, y), "9 cords: values restore and render bit for bit", wrong);
    // block sizes give the same audio
    Buf ref; { Rig r; wide(r); r.block = 512; ref = play(r); }
    for (int bs : {1, 7, 32, 333}) { Rig r; wide(r); r.block = bs; const Buf o = play(r); check(same(ref, o), "block size gives identical audio", bs); }
}

// largest second difference near the events against the same sound left alone
static double secondDiff(const Buf& b, size_t a, size_t e)
{ double m = 0; for (size_t i = std::max<size_t>(a, 2); i < e && i < b.size(); ++i) m = std::max(m, std::fabs((double)b[i] - 2 * (double)b[i - 1] + (double)b[i - 2])); return m; }

static void clickCase(const char* what, const std::function<void(Rig&)>& bed, const std::function<void(Rig&, int)>& change, int states)
{
    double alone = 0;
    for (int s = 0; s < states; ++s)
    {
        Rig r; bed(r); change(r, s); r.on(45); r.run(1.0); alone = std::max(alone, secondDiff(r.L, 22050, r.L.size()));
    }
    Rig r; bed(r); change(r, 0); r.on(45); r.run(0.5); const size_t from = r.L.size();
    for (int k = 1; k <= 24; ++k) { change(r, k % states); r.runN(3001); }
    const double moved = secondDiff(r.L, from, r.L.size());
    if (std::getenv("CLICKDBG")) { for (size_t i = from; i < from + 420; i += 7) std::printf("%zu:%.4f ", i - from, r.L[i]); std::printf("\n"); }
    if (std::getenv("CLICKDBG")) for (size_t i = from + 2; i < r.L.size(); ++i) if (std::fabs(r.L[i] - 2 * r.L[i - 1] + r.L[i - 2]) > 0.006f)
    { std::printf("      at %zu (+%zu after a change):", i, (i - from) % 3001); for (size_t k = i - 4; k < i + 4; ++k) std::printf(" %.5f", r.L[k]); std::printf("\n"); i += 200; }
    check(moved < std::max(alone * 2.0, 0.01), what, moved, alone);
}

static void partClicks()
{
    auto soft = [](Rig& r) { r.plain(); r.put(k_cutoff, 220); r.put(k_reso, 10); r.put(k_m2, 60); };
    clickCase("click: machine switch", soft, [](Rig& r, int s) { r.put(k_machine, (float)s); }, 2);
    clickCase("click: voices switch", soft, [](Rig& r, int s) { r.put(k_voices, (float)s); }, 2);
    clickCase("click: BIG filter type", soft, [](Rig& r, int s) { r.put(k_fbig, (float)s); }, 2);
    clickCase("click: SMALL filter version", [](Rig& r) { r.plain(true); r.put(k_cutoff, 220); }, [](Rig& r, int s) { r.put(k_fsmall, (float)s); }, 3);
    clickCase("click: cord on VCF input 1", [soft](Rig& r) { soft(r); r.put(k_mring, 60); }, [](Rig& r, int s) { r.put(k_c_in1, s ? (float)s_VCO3Saw : 0.0f); }, 2);
    clickCase("click: cord on VCA CV", [soft](Rig& r) { soft(r); r.put(k_vaar, 60); }, [](Rig& r, int s) { r.put(k_c_vacv, s ? (float)s_ADSR : 0.0f); }, 2);
    clickCase("click: mixer level faders", soft, [](Rig& r, int s) { r.put(k_m1, s ? 100.0f : 0.0f); r.put(k_m2, s ? 0.0f : 80.0f); }, 2);
    clickCase("click: volume", soft, [](Rig& r, int s) { r.put(k_volume, s ? -6.0f : -30.0f); }, 2);
    clickCase("click: VCA sliders", soft, [](Rig& r, int s) { r.put(k_vaad, s ? 100.0f : 20.0f); r.put(k_gain, s ? 40.0f : 0.0f); }, 2);
    clickCase("click: cutoff jumps", soft, [](Rig& r, int s) { r.put(k_cutoff, s ? 1500.0f : 200.0f); }, 2);
    clickCase("click: waveform switch (SMALL)", [](Rig& r) { r.plain(true); r.put(k_cutoff, 220); }, [](Rig& r, int s) { r.put(k_w1, (float)s); }, 2);
    clickCase("click: spring and pan", soft, [](Rig& r, int s) { r.put(k_revl, s ? 70.0f : 0.0f); r.put(k_pan, s ? 80.0f : -80.0f); }, 2);
    clickCase("click: echo and chorus", soft, [](Rig& r, int s) { r.put(k_echo, s ? 60.0f : 0.0f); r.put(k_chor, s ? 80.0f : 0.0f); }, 2);
}

// The house click test: every parameter stepped every 11000 samples under a held, quiet note that is as close to a sine as
// each machine gives. In each 440-sample stretch the largest second difference is set against the median one: over 6 times
// and over 0.0006 is flagged. A flagged step is then compared with the same settings left standing (settled): a peak more
// than 1.5 times the settled one is the step itself, the rest is the new sound's own waveform.
static void stepBed(Rig& r, int m)
{
    r.plain(m != 0); r.put(k_volume, -18);
    if (m == 0) { r.put(k_m1, 0); r.put(k_mring, 100); r.put(k_c_in1, (float)s_VCO2Sine); r.put(k_cutoff, 2000); }
    else r.put(k_cutoff, 130);
}
static void partStepAll()
{
    int tested = 0, flagged = 0, real = 0;
    for (int m = 0; m < 2; ++m)
        for (int i = 1; i < Count; ++i)
        {
            if (i == k_tap) continue;
            float home, vals[4];
            { Rig r; stepBed(r, m); home = r.p->getNormalised(i); }
            vals[0] = 1.0f; vals[1] = 0.0f; vals[2] = 0.5f; vals[3] = home;
            Rig r; stepBed(r, m); r.on(45); r.run(0.6);
            const size_t from = r.L.size();
            for (float v : vals) { r.p->setNormalised(i, v); r.runN(11000); }
            ++tested;
            bool hit = false;
            for (size_t at = from; at + 440 <= r.L.size(); at += 440)
            {
                std::vector<double> d(440);
                for (size_t k = 0; k < 440; ++k) { const size_t n = at + k; d[k] = std::fabs((double)r.L[n] - 2.0 * r.L[n - 1] + r.L[n - 2]); }
                const double top = *std::max_element(d.begin(), d.end());
                std::nth_element(d.begin(), d.begin() + 220, d.end());
                hit = hit || (top > 6 * d[220] && top > 0.0006);
            }
            if (!hit) continue;
            ++flagged;
            double settled = 0;
            for (float v : {1.0f, 0.0f, 0.5f, home})
            {
                Rig q; stepBed(q, m); q.p->setNormalised(i, v); q.on(45); q.run(0.6);
                const size_t a = q.L.size(); q.run(0.5); settled = std::max(settled, secondDiff(q.L, a, q.L.size()));
            }
            const double moved = secondDiff(r.L, from, r.L.size());
            // control render: a continuous knob passes every value on the way, so hold it at 19 values between and
            // measure those too (a pitch or cutoff sweep can be louder half way than at any of its ends)
            double path = settled;
            if (moved > std::max(1.5 * settled, 0.0006) && r.p->param(i).kind == mpc::Param::Kind::Float)
                for (int s = 1; s < 20; ++s)
                {
                    Rig q; stepBed(q, m); q.p->setNormalised(i, (float)s * 0.05f); q.on(45); q.run(0.6);
                    const size_t a = q.L.size(); q.run(0.3); path = std::max(path, secondDiff(q.L, a, q.L.size()));
                }
            if (path > settled) std::printf("      control, %s held at values on the way: %.4f\n", r.p->param(i).name.c_str(), path);
            const bool click = moved > std::max(1.5 * path, 0.0006);
            real += click;
            std::printf("      %s %s: flagged; stepping %.4f, settled %.4f%s\n", m ? "SMALL" : "BIG", r.p->param(i).name.c_str(), moved, settled, click ? "  <- STEP" : "");
        }
    std::printf("      step every parameter: %d tested, %d flagged by the 6x / 0.0006 rule, %d above 1.5x their settled sound\n", tested, flagged, real);
    check(real == 0, "step every parameter: steps louder than the settled sound (flagged, over)", flagged, real);
}

static void partPrograms()
{
    double top = 0; int bad = 0, dead = 0;
    for (int i = 0; i < 64; ++i)
    {
        Rig r; r.prog(i);
        for (int n : {40, 52, 55, 59}) r.on(n, 100);
        r.run(1.5); for (int n : {40, 52, 55, 59}) r.off(n); r.run(1.0);
        if (!finite(r.L) || !finite(r.R)) ++bad;
        if (peak(r.L) < 0.03) { ++dead; std::printf("      silent: %s\n", kPrograms[i].name); }
        top = std::max(top, std::max(peak(r.L), peak(r.R)));
    }
    check(bad == 0, "64 programs: finite", bad);
    check(dead == 0, "64 programs: all sound", dead);
    check(top < 0.99, "64 programs: peak with four keys", top);
    // every choice of every switch and cord, extreme faders: finite and bounded
    { uint32_t s = 12345; auto rnd = [&]() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (float)(s & 0xffffff) / 16777216.0f; };
      Rig r; int nbad = 0; double mx = 0;
      for (int it = 0; it < 400; ++it)
      {
          for (int i = 1; i < Count; ++i) if (rnd() < 0.3f) r.p->setNormalised(i, rnd() < 0.3f ? (rnd() < 0.5f ? 0.0f : 1.0f) : rnd());
          r.block = 1 + (int)(rnd() * 511);
          if (rnd() < 0.5f) r.on(24 + (int)(rnd() * 84)); else r.off(24 + (int)(rnd() * 84));
          if (rnd() < 0.05f) r.send(MidiEvent::cc(0, 123, 0));
          r.clear(); r.run(0.05);
          if (!finite(r.L) || !finite(r.R)) ++nbad;
          mx = std::max(mx, std::max(peak(r.L), peak(r.R)));
      }
      check(nbad == 0 && mx <= 1.0, "400 random settings: finite, never above full scale", nbad, mx); }
}

static void partCpu()
{
    double worst = 0; const char* who = "";
    double mono = 0;
    auto cost = [](int prog, bool four)
    {
        Rig r; if (prog >= 0) r.prog(prog);
        if (four) { r.put(k_voices, 1); r.put(k_revl, 40); r.put(k_echo, 40); r.put(k_chor, 40); }
        for (int n : {40, 52, 55, 59}) r.on(n, 100);
        r.run(0.2);
        double best = 1e9;
        for (int k = 0; k < 4; ++k) { r.clear(); const auto t0 = std::chrono::steady_clock::now(); r.run(1.0); best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count()); }
        return best * 100.0;
    };
    for (int i = 0; i < 64; ++i)
    {
        const double c = cost(i, false);
        if (c > worst) { worst = c; who = kPrograms[i].name; }
        Rig r; r.prog(i); if (r.p->get(k_voices) < 0.5f) mono = std::max(mono, c);
    }
    std::printf("      CPU worst one-voice program: %.2f %% of a core\n", mono);
    std::printf("      CPU worst program: %.2f %% of a core (%s)\n", worst, who);
    check(worst < 3.0, "CPU worst program under 3 % of a PC core", worst);
    const double four = cost(-1, true);
    check(four < 3.0, "CPU Poly 4 + every effect", four);
}

int main(int argc, char** argv)
{
    static void (*parts[])() = {partPitch, partSyncFmRing, partFilter, partEnv, partKeys, partSH, partCords, partState, partClicks, partStepAll, partPrograms, partCpu};
    const int n = (int)(sizeof parts / sizeof parts[0]);
    const std::string a = argc > 1 ? argv[1] : "";
    if (a == "--parts") { std::printf("%d", n); return 0; }
    if (a == "--part") { parts[std::atoi(argv[2]) - 1](); return fails ? 1 : 0; }
    if (a == "--bench")
    {
        for (int prog : {0, 1, 15, 16, 32})
        {
            Rig r; r.prog(prog); for (int k : {40, 52, 55, 59}) r.on(k, 100); r.run(0.2);
            double best = 1e9;
            for (int k = 0; k < 6; ++k) { r.clear(); const auto t0 = std::chrono::steady_clock::now(); r.run(0.5); best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count()); }
            std::printf("BENCH %-22s %.2f %%\n", kPrograms[prog].name, best * 200);
        }
        return 0;
    }
    if (a == "--level")
    {
        for (int i = std::atoi(argv[2]); i < 64; i += std::atoi(argv[3]))
        {
            Rig r; r.prog(i);
            for (int k : {48}) r.on(k, 100);
            r.run(1.2);
            // loudness: the loudest 400 ms of the note; peak: a four-note chord
            double loud = 0; for (size_t at = 0; at + 17640 <= r.L.size(); at += 4410) loud = std::max(loud, std::sqrt(0.5 * (std::pow(rms(r.L, at, at + 17640), 2) + std::pow(rms(r.R, at, at + 17640), 2))));
            Rig q; q.prog(i); for (int k : {40, 52, 55, 59}) q.on(k, 110); q.run(1.5);
            double top = std::max(peak(q.L), peak(q.R));
            Rig b; b.prog(i); for (int k : {36, 39, 31}) { b.on(k, 110); b.run(0.4); b.off(k); b.run(0.05); }   // low notes on a resonance
            top = std::max(top, std::max(peak(b.L), peak(b.R)));
            std::printf("L\t%d\t%.3f\t%.4f\n", i, db(loud), top);
        }
        return 0;
    }
    if (a == "--wav")
    {
        const std::string dir = argv[2];
        struct D { const char* file; int prog; int kind; };
        const D d[] = {{"big_bass", 1, 0}, {"big_lead", 6, 1}, {"big_pad", 11, 3}, {"big_patch_steps", 17, 2}, {"big_brass_chord", 15, 2},
                       {"small_bass", 39, 0}, {"small_lead", 44, 1}, {"small_duo_chord", 33, 2}, {"small_pad", 48, 3}, {"big_bell", 20, 1}, {"small_acid", 40, 0}, {"small_steps", 52, 2}};
        const int nd = (int)(sizeof d / sizeof d[0]);
        for (int i = std::atoi(argv[3]); i < nd; i += std::atoi(argv[4]))
        {
            Rig r; r.prog(d[i].prog);
            auto note = [&](int m, double len, double gap) { r.on(m); r.run(len); r.off(m); r.run(gap); };
            if (d[i].kind == 0) for (int m : {36, 36, 39, 36, 43, 41, 34, 36}) note(m, 0.22, 0.04);
            else if (d[i].kind == 1) for (int m : {60, 63, 67, 70, 72, 67}) note(m, 0.45, 0.05);
            else if (d[i].kind == 2) { for (int m : {48, 55, 63, 67}) r.on(m); r.run(2.5); for (int m : {48, 55, 63, 67}) r.off(m); r.run(0.3); for (int m : {46, 53}) r.on(m); r.run(1.5); for (int m : {46, 53}) r.off(m); }
            else { for (int m : {48, 55, 60, 64}) r.on(m); r.run(4.0); for (int m : {48, 55, 60, 64}) r.off(m); }
            r.run(1.5);
            const uint32_t n2 = (uint32_t)r.L.size(), bytes = n2 * 4;
            std::ofstream f(dir + "/" + d[i].file + ".wav", std::ios::binary);
            auto u32 = [&](uint32_t v) { f.write((const char*)&v, 4); }; auto u16 = [&](uint16_t v) { f.write((const char*)&v, 2); };
            f << "RIFF"; u32(36 + bytes); f << "WAVEfmt "; u32(16); u16(1); u16(2); u32(44100); u32(44100 * 4); u16(4); u16(16); f << "data"; u32(bytes);
            for (uint32_t k = 0; k < n2; ++k) for (const Buf* b : {&r.L, &r.R}) u16((uint16_t)(int16_t)std::max(-32767.0f, std::min(32767.0f, (*b)[k] * 32767.0f)));
            double cen = 0, w = 0; const auto s = spectrum(r.L, 8192); for (size_t k = 1; k < s.size(); ++k) { cen += s[k] * s[k] * (double)k * 44100.0 / 32768; w += s[k] * s[k]; }
            double jump = 0; for (size_t k = 1; k < r.L.size(); ++k) jump = std::max(jump, (double)std::fabs(r.L[k] - r.L[k - 1]));
            std::printf("DEMO %-18s %-24s rms %.1f dB  peak %.2f  centroid %.0f Hz  biggest step %.2f\n", d[i].file, kPrograms[d[i].prog].name, db(rms(r.L)), peak(r.L), cen / w, jump);
        }
        return 0;
    }
    return 2;
}
