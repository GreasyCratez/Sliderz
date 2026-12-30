// GreasyCratez Sliderz - decimator and effects. SPDX-License-Identifier: MIT
// voice sum -> halfband to the host rate -> DC block -> spring (BIG) -> echo -> chorus -> width -> volume -> soft limit
#pragma once
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace sz {

// 47-tap halfband low-pass (Kaiser), every other tap zero except the centre.
struct HalfBand
{
    static constexpr int kTaps = 47, kSize = 64;
    float h[12] = {};                         // taps at odd distances 1, 3, ... 23
    float buf[kSize] = {};
    int pos = 0;
    static double bessel0(double x)
    {
        double s = 1, t = 1;
        for (int k = 1; k < 30; ++k) { t *= (x / (2 * k)) * (x / (2 * k)); s += t; }
        return s;
    }
    HalfBand()
    {
        const double beta = 7.0, mid = 23.0, pi = 3.14159265358979;
        double sum = 0.5;
        for (int i = 0; i < 12; ++i)
        {
            const double n = 2 * i + 1, r = n / (mid + 1);
            const double w = bessel0(beta * std::sqrt(1 - r * r)) / bessel0(beta);
            h[i] = (float)(std::sin(pi * n / 2) / (pi * n) * w);
            sum += 2 * h[i];
        }
        for (float& v : h) v = (float)(v * 0.5 / (sum - 0.5));
    }
    void clear() { std::memset(buf, 0, sizeof buf); }
    float run(float a, float b)               // two samples in, one out
    {
        buf[pos] = a; pos = (pos + 1) & (kSize - 1);
        buf[pos] = b; pos = (pos + 1) & (kSize - 1);
        const int c = pos - 24;               // centre
        float y = 0.5f * buf[c & (kSize - 1)];
        for (int i = 0; i < 12; ++i) y += h[i] * (buf[(c - 2 * i - 1) & (kSize - 1)] + buf[(c + 2 * i + 1) & (kSize - 1)]);
        return y;
    }
};

struct Line
{
    std::vector<float> b;
    int w = 0, mask = 0;
    void init(int n) { int s = 1; while (s < n) s <<= 1; b.assign((size_t)s, 0.0f); mask = s - 1; w = 0; }
    void clear() { if (!b.empty()) std::memset(b.data(), 0, b.size() * sizeof(float)); }
    void put(float v) { b[(size_t)w] = v; w = (w + 1) & mask; }
    float at(float delay) const               // samples ago, fractional
    {
        const int d = (int)delay;
        const float f = delay - (float)d;
        const float a = b[(size_t)((w - d) & mask)], c = b[(size_t)((w - d - 1) & mask)];
        return a + (c - a) * f;
    }
};

struct Spring                                  // one spring: a delay loop with a chain of all-passes (the "boing")
{
    static constexpr int kStages = 20;
    Line line;
    float z[kStages] = {};
    float lp = 0, hp = 0, fb = 0;
    float len = 1000;
    void init(float sr, float ms) { line.init((int)(sr * 0.08f)); len = sr * ms * 0.001f; }
    void clear() { line.clear(); std::memset(z, 0, sizeof z); lp = hp = fb = 0; }
    float run(float x, float kLp, float kHp)
    {
        float y = x + fb;
        for (int i = 0; i < kStages; ++i)
        {
            const float v = y + 0.62f * z[i];
            y = z[i] - 0.62f * v;
            z[i] = v;
        }
        line.put(y);
        const float d = line.at(len);
        lp += (d - lp) * kLp;
        hp += (lp - hp) * kHp;
        fb = (lp - hp) * 0.78f + 1e-18f;
        return lp - hp;
    }
};

struct FxCtl
{
    float revL = 0, revR = 0, echo = 0, etime = 0.35f, efb = 0.35f, etone = 0.5f, chor = 0, crate = 30, width = 1;
    bool spring = true;                        // BIG: the springs are always fed, so turning them up cannot click
};

struct Fx
{
    Spring spL, spR;
    Line echoLine, chL, chR;
    float sr = 44100, delayNow = 0, echoLp = 0, lfo = 0;
    float send[8] = {};                        // glided levels
    float kLp = 0.3f, kHp = 0.01f;
    int tail = 0, ring = 0;                    // samples the springs may still be heard

    void init(float maxSr) { echoLine.init((int)(maxSr * 1.05f)); chL.init(4096); chR.init(4096); spL.line.init((int)(maxSr * 0.08f)); spR.line.init((int)(maxSr * 0.08f)); }
    void prepare(float rate)
    {
        sr = rate;
        spL.len = rate * 0.0329f; spR.len = rate * 0.0411f;
        kLp = 1.0f - std::exp(-6.2831853f * 4200.0f / rate);
        kHp = 1.0f - std::exp(-6.2831853f * 130.0f / rate);
    }
    void clear() { spL.clear(); spR.clear(); echoLine.clear(); chL.clear(); chR.clear(); echoLp = lfo = 0; delayNow = 0; tail = 0; ring = 0; for (float& s : send) s = 0; }

    void run(const float* in, float* L, float* R, int n, const FxCtl& c, float panL, float panR)
    {
        const float want[8] = {c.revL, c.revR, c.echo, c.chor, c.width, c.efb, panL, panR};
        if (c.spring) ring = (int)(sr * 4.0f);
        else if (ring > 0 && (ring -= n) <= 0) { spL.clear(); spR.clear(); }
        const float wantDelay = c.etime * sr;
        if (delayNow <= 0) { delayNow = wantDelay; for (int i = 0; i < 8; ++i) send[i] = want[i]; }
        const float tone = 1.0f - std::exp(-6.2831853f * (700.0f * std::pow(12.0f, c.etone)) / sr);
        const float rate = (0.1f + c.crate * c.crate * 6.0f) / sr;
        for (int i = 0; i < n; ++i)
        {
            for (int k = 0; k < 8; ++k) send[k] += (want[k] - send[k]) * 0.002f;
            delayNow += (wantDelay - delayNow) * 0.0001f;
            const float x = in[i];
            float l = x * send[6], r = x * send[7];
            if (ring > 0)
            {
                l += spL.run(x * 0.5f, kLp, kHp) * send[0];
                r -= spR.run(x * 0.5f, kLp, kHp) * send[1];   // the right output is inverted, as the original wires it
            }
            const float e = echoLine.at(delayNow);
            echoLp += (e - echoLp) * tone;
            echoLine.put((l + r) * 0.5f + echoLp * send[5]);
            l += echoLp * send[2];
            r += echoLp * send[2];
            lfo += rate; if (lfo >= 1.0f) lfo -= 1.0f;
            const float ph2 = lfo + 0.25f >= 1.0f ? lfo - 0.75f : lfo + 0.25f;
            const float t1 = lfo < 0.5f ? 4.0f * lfo - 1.0f : 3.0f - 4.0f * lfo;
            const float t2 = ph2 < 0.5f ? 4.0f * ph2 - 1.0f : 3.0f - 4.0f * ph2;
            chL.put(l); chR.put(r);
            const float wet = send[3];
            const float cl = chL.at(sr * (0.0090f + 0.0035f * t1)), cr = chR.at(sr * (0.0090f + 0.0035f * t2));
            l = l * (1.0f - 0.35f * wet) + cl * 0.75f * wet;
            r = r * (1.0f - 0.35f * wet) + cr * 0.75f * wet;
            const float m = 0.5f * (l + r), s = 0.5f * (l - r) * send[4];
            L[i] = m + s; R[i] = m - s;
        }
    }
};

} // namespace sz
