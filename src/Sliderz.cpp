// GreasyCratez Sliderz - two slider synths in one for Akai MPC standalone: a patchable three-oscillator one (BIG) and a
// duophonic two-oscillator one (SMALL).
//
// SPDX-License-Identifier: MIT
//
// Signal flow: MIDI -> key stack (mono / duophonic / four voices) -> voices at twice the host rate (sz_engine.h) ->
// halfband -> DC block -> spring (BIG) -> echo -> chorus -> volume -> soft limit (sz_fx.h).
// Files: sz_params.h (generated contract, tools/panel.py), sz_bank.h (programs, tools/bank.py). Numbers: docs/DESIGN.md.
#include "sz_engine.h"
#include "gc_levels.h"
#include "sz_fx.h"
#include "sz_bank.h"
#include "mpc_cc_map.h"
#include "gc_preset_report.h"

#include <atomic>
#include <cstdio>

using namespace sz;

class Sliderz : public mpc::Plugin
{
public:
    static constexpr int kKeys = 16, kBase = kTick, kFine = kTick * kOs;

    Voice v_[kVoices];
    HalfBand half_;
    Fx fx_;
    FxCtl fxc_;
    Ctl ctl_, next_;
    Patch sm_{};
    bool fresh_ = true, pending_ = false;
    float fade_ = 1.0f;
    int hold_ = 0;                                        // stay silent while a swapped patch passes the decimator
    float lv_[Ctl::Levels] = {};
    float vol_ = 0, panL_ = 1, panR_ = 1, dcX_ = 0, dcY_ = 0;
    float sr_ = 44100.0f;
    mpc::CcMap ccMap_;
    std::atomic<bool> clearReq_{true};

    struct Key { int note; float vel; bool down; uint32_t order; };
    Key keys_[kKeys];
    int nKeys_ = 0;
    uint32_t order_ = 0, age_ = 0;
    bool pedal_ = false;
    float bend_ = 0, wheel_ = 0;

    float lfoPh_ = 0, noisePink_[3] = {0, 0, 0}, noiseLow_ = 0;
    uint32_t rnd_ = 0x9e3779b9u;
    bool lastSquare_ = false;

    float bufL_[kBase] = {}, bufR_[kBase] = {};
    int bufPos_ = kBase;
    int silent_ = 1 << 28;
    int quiet_ = 0;                                       // no report to the host just after a load

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo info;
        info.name = "Sliderz";
        info.vendor = "GreasyCratez";
        info.isInstrument = true;
        info.uniqueId = MPC_FOURCC('S', 'l', 'd', 'z');
        info.version = 1010;
        info.numInputs = 0;
        info.numOutputs = 2;
        info.tailSamples = 441000;
        return info;
    }

    Sliderz() : mpc::Plugin(makeInfo())
    {
        std::vector<float> base;
        for (int i = 0; i < Count; ++i)
        {
            mpc::Param d = descriptor(i);
            if (i == k_tap) d.automatable = false;                    // a one-shot touch key
            addParam(d);
            base.push_back(d.def);
        }
        for (const Program& pr : kPrograms)
        {
            std::vector<float> v = base;
            for (int j = 0; j < pr.count; ++j) v[(size_t)pr.set[j].id] = pr.set[j].v;
            addProgram(pr.name, gclev::level(pr.name, v));
        }
        fx_.init(192000.0f);
        for (int i = 0; i < kVoices; ++i) { v_[i].rnd = 0x1234567u + 7919u * (uint32_t)i; v_[i].clear(); }
    }

    bool formatValue(int i, float v, std::string& out) override
    {
        char b[24];
        if ((i == k_c1 && get(k_r1) >= 0.5f) || (i == k_c2 && get(k_r2) >= 0.5f) || (i == k_c3 && get(k_r3) >= 0.5f))
        {
            const bool small = get(k_machine) >= 0.5f;
            const float hz = (small ? 0.2f : 0.03f) * std::pow(small ? 100.0f : 1000.0f, (v + 36.0f) / 72.0f);
            std::snprintf(b, sizeof b, hz < 1.0f ? "%.2f Hz" : "%.1f Hz", (double)hz);
        }
        else if (i == k_att || i == k_dec || i == k_rel || i == k_aratt || i == k_arrel || i == k_etime)
        {
            if (v < 999.5f) std::snprintf(b, sizeof b, "%.0f ms", (double)v);
            else std::snprintf(b, sizeof b, "%.1f s", (double)(v * 0.001f));
        }
        else if (i == k_cutoff || i == k_hpf)
        {
            if (i == k_hpf && v < 16.5f) { out = "Off"; return true; }
            if (v < 999.5f) std::snprintf(b, sizeof b, "%.0f Hz", (double)v);
            else std::snprintf(b, sizeof b, "%.1f k", (double)(v * 0.001f));
        }
        else return false;
        out = b;
        return true;
    }

    void prepare(double, int) override { reset(); }
    void reset() override { clearReq_.store(true, std::memory_order_release); }

    // ----- keys ------------------------------------------------------------------------------------------------------
    void removeKey(int k) { for (int i = k; i + 1 < nKeys_; ++i) keys_[i] = keys_[i + 1]; --nKeys_; }

    // What the held keys mean for voice 0 (mono and duophonic).
    void assignMono(bool newKey)
    {
        Voice& x = v_[0];
        if (nKeys_ == 0) { x.gate = false; return; }
        int lo = 0, hi = 0, last = 0;
        for (int i = 1; i < nKeys_; ++i)
        {
            if (keys_[i].note < keys_[lo].note) lo = i;
            if (keys_[i].note > keys_[hi].note) hi = i;
            if (keys_[i].order > keys_[last].order) last = i;
        }
        if (ctl_.small) { x.key1 = (float)keys_[lo].note; x.key2 = (float)keys_[hi].note; }
        else
        {
            const int k = ctl_.prio == 0 ? lo : ctl_.prio == 1 ? hi : last;
            x.key1 = x.key2 = (float)keys_[k].note;
        }
        const bool was = x.gate;
        x.gate = true;
        if (newKey)
        {
            x.velocity = keys_[last].vel;
            if (!was || !ctl_.singleTrig)
            {
                x.trig = true;
                if (ctl_.keysSample) sampleKeys(x);
            }
            if (!was && !x.live) { x.cur1 = x.key1; x.cur2 = x.key2; }
        }
    }
    void sampleKeys(Voice& x)
    {
        x.hold = clampf(ctl_.shaL * (ctl_.sha ? x.o1.pulse : x.o1.saw) + ctl_.shbL * (ctl_.shb ? x.o2.pulse : x.rand11()), -1.0f, 1.0f);
    }

    void polyOn(int note, float vel)
    {
        int best = -1;
        for (int i = 0; i < kVoices && best < 0; ++i) if (v_[i].note == note && v_[i].live) best = i;
        for (int i = 0; i < kVoices && best < 0; ++i) if (!v_[i].live && !v_[i].gate) best = i;
        if (best < 0)
        {
            for (int i = 0; i < kVoices; ++i) if (!v_[i].gate && (best < 0 || v_[i].age < v_[best].age)) best = i;
            if (best < 0) for (int i = 0; i < kVoices; ++i) if (best < 0 || v_[i].age < v_[best].age) best = i;
        }
        Voice& x = v_[best];
        const bool was = x.live;
        x.note = note; x.velocity = vel; x.gate = true; x.trig = true; x.age = ++age_;
        x.key1 = x.key2 = (float)note;
        if (!was) { x.cur1 = x.cur2 = (float)note; }
        if (ctl_.keysSample) sampleKeys(x);
    }

    void noteOn(int note, float vel)
    {
        for (int i = 0; i < nKeys_; ++i) if (keys_[i].note == note) { removeKey(i); break; }
        if (nKeys_ == kKeys) removeKey(0);
        keys_[nKeys_++] = {note, vel, true, ++order_};
        if (ctl_.voices > 1) polyOn(note, vel);
        else assignMono(true);
        silent_ = 0;
    }
    void release(int i)
    {
        const int note = keys_[i].note;
        removeKey(i);
        if (ctl_.voices > 1) { for (Voice& x : v_) if (x.gate && x.note == note) x.gate = false; }
        else assignMono(false);
    }
    void noteOff(int note)
    {
        for (int i = 0; i < nKeys_; ++i)
            if (keys_[i].note == note && keys_[i].down) { keys_[i].down = false; if (!pedal_) release(i); return; }
    }
    void pedalUp() { for (int i = nKeys_ - 1; i >= 0; --i) if (i < nKeys_ && !keys_[i].down) release(i); }
    void allOff() { nKeys_ = 0; pedal_ = false; for (Voice& x : v_) x.gate = false; }

    // The number of voices changed (only while faded out): hand the held keys to the new arrangement.
    void reassign()
    {
        for (int i = 0; i < kVoices; ++i) { v_[i].gate = false; if (i > 0) v_[i].clear(); }
        if (ctl_.voices > 1) { for (int i = 0; i < nKeys_; ++i) polyOn(keys_[i].note, keys_[i].vel); }
        else assignMono(false);
    }

    void handleMidi(const mpc::MidiEvent& e)
    {
        if (ccMap_.handle(*this, e)) return;
        if (e.isNoteOn()) noteOn(e.note(), (float)e.velocity() / 127.0f);
        else if (e.isNoteOff()) noteOff(e.note());
        else if (e.isAllNotesOff()) allOff();
        else if (e.isPitchBend()) bend_ = clampf((float)e.pitchBend() / 8191.0f, -1.0f, 1.0f);
        else if (e.isController())
        {
            if (e.controller() == 1) wheel_ = (float)e.controllerValue() / 127.0f;
            else if (e.controller() == 64)
            {
                const bool on = e.controllerValue() >= 64;
                const bool was = pedal_;
                pedal_ = on;
                if (was && !on) pedalUp();
            }
        }
    }

    // ----- the patch bay's touch keys ---------------------------------------------------------------------------------
    void taps(Patch& p)
    {
        const int t = (int)(p[k_tap] + 0.5f);
        if (t == 0) return;
        set(k_tap, 0.0f); p[k_tap] = 0.0f;
        if (quiet_ > 0 || t > DestCount) return;
        const int c = kCord0 + t - 1, from = (int)(p[k_psrc] + 0.5f);
        const int now = (int)(p[(size_t)c] + 0.5f);
        const float nv = now == from ? 0.0f : (float)from;       // a second tap with the same source unplugs
        set(c, nv); p[(size_t)c] = nv;
        notifyHostParameterChanged(c);
        notifyHostParameterChanged(k_tap);
        requestDisplayUpdate();
    }

    // ----- control rate ------------------------------------------------------------------------------------------------
    static bool sameShape(const Ctl& a, const Ctl& b)
    {
        return a.small == b.small && a.voices == b.voices && !std::memcmp(a.cord, b.cord, sizeof a.cord) && a.lf1 == b.lf1 && a.lf2 == b.lf2
            && a.lf3 == b.lf3 && a.sync == b.sync && a.w1 == b.w1 && a.w2 == b.w2 && a.sfm1a == b.sfm1a && a.sfm1b == b.sfm1b && a.sfm2a == b.sfm2a
            && a.sfm2b == b.sfm2b && a.spw1 == b.spw1 && a.spw2 == b.spw2 && a.snr == b.snr && a.skb == b.skb && a.smod == b.smod
            && a.senv == b.senv && a.svca == b.svca && a.sha == b.sha && a.shb == b.shb && a.ftype == b.ftype && a.prio == b.prio
            && a.envRepeat == b.envRepeat && a.arRepeat == b.arRepeat && a.keysSample == b.keysSample;
    }

    void control(const Patch& p)
    {
        // continuous values glide over about 10 ms; switches and choices are taken as they are
        const float a = 1.0f - std::exp(-(float)kTick / (0.010f * sr_));
        bool changed = fresh_;
        for (int i = 0; i < Count; ++i)
        {
            const mpc::Param& d = param(i);
            float& s = sm_[(size_t)i];
            const float want = p[(size_t)i];
            if (s == want && !fresh_) continue;
            if (fresh_ || d.kind != mpc::Param::Kind::Float) s = want;
            else if (d.logarithmic) { s *= 1.0f + (want / s - 1.0f) * a; if (std::fabs(s - want) < 0.001f * want) s = want; }
            else { s += (want - s) * a; if (std::fabs(s - want) < 0.001f * (d.max - d.min)) s = want; }
            changed = true;
        }
        if (changed) derive(sm_, sr_, next_);
        if (fresh_) { ctl_ = next_; fresh_ = false; pending_ = false; fade_ = 1.0f; std::memcpy(lv_, ctl_.level, sizeof lv_); reassign(); }
        else if (changed)
        {
            if (sameShape(ctl_, next_)) { ctl_ = next_; pending_ = false; }
            else pending_ = true;
        }
        if (pending_ && (fade_ <= 0.0f || silent_ > (int)sr_))
        {
            const bool voices = ctl_.voices != next_.voices || ctl_.small != next_.small || ctl_.prio != next_.prio;
            const bool filter = ctl_.ftype != next_.ftype;
            // sync coming on, while muted: put VCO2 in step now, not at VCO1's next cycle in the middle of the fade-in
            if (next_.sync && !ctl_.sync) for (Voice& x : v_) x.o2.ph = x.o1.ph;
            ctl_ = next_; pending_ = false;
            std::memcpy(lv_, ctl_.level, sizeof lv_);
            if (voices) { half_.clear(); dcX_ = dcY_ = 0; }
            if (filter) for (Voice& x : v_) x.filt.clear();
            if (voices) reassign();
            hold_ = 128;
        }
        fxc_.revL = ctl_.small ? 0.0f : sm_[k_revl] * sm_[k_revl] * 0.0001f * 1.6f;
        fxc_.revR = ctl_.small ? 0.0f : sm_[k_revr] * sm_[k_revr] * 0.0001f * 1.6f;
        fxc_.spring = !ctl_.small;
        fxc_.echo = sm_[k_echo] * 0.008f;
        fxc_.etime = p[k_etime] * 0.001f;
        fxc_.efb = sm_[k_efb] * 0.01f;
        fxc_.etone = sm_[k_etone] * 0.01f;
        fxc_.chor = sm_[k_chor] * 0.01f;
        fxc_.crate = sm_[k_crate] * 0.01f;
        fxc_.width = sm_[k_width] * 0.01f;
    }

    void makeTick(const mpc::ProcessContext& ctx, int done)
    {
        float noise[kFine], sine[kFine], square[kFine];
        bool edge[kFine];
        const int os = ctl_.os, fine = kBase * os;              // voice samples in this tick
        const float fs = sr_ * (float)os, invFs = 1.0f / fs;
        float hz = ctl_.lfoHz;
        if (ctl_.lfoBeats > 0.0f)
        {
            const double bpm = ctx.transport.tempoValid && ctx.transport.bpm > 20.0 && ctx.transport.bpm < 400.0 ? ctx.transport.bpm : 120.0;
            hz = (float)(bpm / 60.0) / ctl_.lfoBeats;
            if (ctx.transport.playing && ctx.transport.ppqValid)      // locked to the song: the same bar gives the same steps
            {
                const double at = ctx.transport.ppqPos + (double)done / sr_ * bpm / 60.0;
                const double q = at / ctl_.lfoBeats;
                lfoPh_ = (float)(q - std::floor(q));
            }
        }
        const float inc = hz * invFs, tone = os == 1 ? 0.7f : 1.0f;   // white noise at half the rate is 3 dB denser
        for (int i = 0; i < fine; ++i)
        {
            rnd_ ^= rnd_ << 13; rnd_ ^= rnd_ >> 17; rnd_ ^= rnd_ << 5;
            const float w = (float)(int32_t)rnd_ * (1.0f / 2147483648.0f);
            noisePink_[0] = 0.99883f * noisePink_[0] + w * 0.0393f;      // pink: three one-poles (rates for 88.2 kHz)
            noisePink_[1] = 0.98300f * noisePink_[1] + w * 0.1050f;
            noisePink_[2] = 0.79000f * noisePink_[2] + w * 0.3000f;
            const float pink = (noisePink_[0] + noisePink_[1] + noisePink_[2] + w * 0.15f) * 0.55f;
            noiseLow_ += (w - noiseLow_) * 0.012f;
            noise[i] = (w * ctl_.noiseW + pink * ctl_.noiseP + noiseLow_ * 6.0f * ctl_.noiseL) * tone;
            lfoPh_ += inc; if (lfoPh_ >= 1.0f) lfoPh_ -= 1.0f;
            sine[i] = sin01(lfoPh_);
            const bool sq = lfoPh_ < 0.5f;
            square[i] = sq ? 1.0f : 0.0f;
            edge[i] = sq && !lastSquare_;
            lastSquare_ = sq;
        }
        float mono[kFine];
        for (float& m : mono) m = 0.0f;
        const float scale = ctl_.voices > 1 ? 0.6f : 1.0f;
        const float range = std::round(sm_[k_bend]);
        const float tune = sm_[k_tune] * 0.01f + 12.0f * (std::floor(sm_[k_octave] + 0.5f) - 2.0f);
        float step[Ctl::Levels], lvEnd[Ctl::Levels];
        for (int k = 0; k < Ctl::Levels; ++k)
        {
            lvEnd[k] = lv_[k] + (ctl_.level[k] - lv_[k]) * 0.2f;
            if (std::fabs(ctl_.level[k] - lvEnd[k]) < 1e-5f) lvEnd[k] = ctl_.level[k];
            step[k] = (lvEnd[k] - lv_[k]) / (float)fine;
        }
        bool busy = false;
        for (int vi = 0; vi < ctl_.voices; ++vi)
        {
            Voice& x = v_[vi];
            if (!x.live && !x.gate && !x.trig && ctl_.level[Ctl::gain] <= 0.0f && !(ctl_.level[Ctl::vaar] > 0 && ctl_.cord[d_vacv])) continue;
            busy = true;
            x.slowStep();
            float lv[Ctl::Levels];
            std::memcpy(lv, lv_, sizeof lv);
            Bus b;
            b.wheel = wheel_; b.bend = bend_ * range; b.tune = tune;
            for (int i = 0; i < fine; ++i)
            {
                for (int k = 0; k < Ctl::Levels; ++k) lv[k] += step[k];
                b.noise = noise[i]; b.lfoSine = sine[i]; b.lfoSquare = square[i]; b.clockEdge = edge[i];
                float vcf, vca;
                x.run(ctl_, b, lv, invFs, vcf, vca);
                const float out = ctl_.small ? vca : lv[Ctl::mxf] * vcf + lv[Ctl::mxa] * vca;
                mono[i] += out * scale;
            }
        }
        std::memcpy(lv_, lvEnd, sizeof lv_);

        float base[kBase];
        bool bad = false;
        const float dc = 1.0f - 6.2831853f * 8.0f / sr_;
        for (int i = 0; i < kBase; ++i)
        {
            const float y = (os == 2 ? half_.run(mono[2 * i], mono[2 * i + 1]) : mono[i]) * 0.7f;
            dcY_ = y - dcX_ + dc * dcY_ + 1e-20f;
            dcX_ = y;
            base[i] = dcY_;
            bad = bad || !(std::fabs(dcY_) < 40.0f);
        }
        if (bad)                                            // cannot happen; if it ever does, silence instead of noise
        {
            for (int vi = 0; vi < kVoices; ++vi) v_[vi].clear();
            half_.clear(); fx_.clear(); dcX_ = dcY_ = 0;
            for (float& s : base) s = 0;
            reassign();
        }
        const float pan = sm_[k_pan] * 0.01f;
        const float panL = ctl_.small ? 1.0f : std::min(1.0f, 1.0f - pan), panR = ctl_.small ? 1.0f : std::min(1.0f, 1.0f + pan);
        fx_.run(base, bufL_, bufR_, kBase, fxc_, panL, panR);

        const float vol = std::pow(10.0f, sm_[k_volume] * 0.05f) * (sm_[k_volume] <= -39.9f ? 0.0f : 1.0f);
        float peak = 0.0f;
        const float fadeStep = 1.0f / (0.004f * sr_);
        for (int i = 0; i < kBase; ++i)
        {
            vol_ += (vol - vol_) * 0.01f;
            if (hold_ > 0) --hold_;
            else fade_ = clampf(fade_ + (pending_ ? -fadeStep : fadeStep), 0.0f, 1.0f);
            for (float* ch : {bufL_, bufR_})
            {
                float y = ch[i] * vol_ * (fade_ * fade_ * (3.0f - 2.0f * fade_)) * 1.4f;   // eased ends: no corner
                const float m = std::fabs(y);
                if (m > 0.7f) y = (y > 0 ? 1.0f : -1.0f) * (0.7f + 0.28f * softsat((m - 0.7f) / 0.28f));
                ch[i] = y;
                peak = std::max(peak, std::fabs(y));
            }
        }
        if (busy || pending_ || peak > 1e-5f) silent_ = 0; else silent_ += kBase;
    }

    void startClean(float rate, const Patch& p)
    {
        sr_ = rate;
        for (int i = 0; i < kVoices; ++i) v_[i].clear();
        half_.clear(); fx_.prepare(sr_); fx_.clear(); ccMap_.reset();
        nKeys_ = 0; pedal_ = false; bend_ = wheel_ = 0;
        lfoPh_ = 0; lastSquare_ = false; rnd_ = 0x9e3779b9u; noisePink_[0] = noisePink_[1] = noisePink_[2] = 0; noiseLow_ = 0;
        dcX_ = dcY_ = 0; fade_ = 1; hold_ = 0; fresh_ = true; pending_ = false; bufPos_ = kBase; silent_ = 1 << 28;
        quiet_ = (int)(1.0f * sr_);
        vol_ = std::pow(10.0f, p[k_volume] * 0.05f);
    }

    void process(mpc::ProcessContext& ctx) override
    {
        if (ctx.numOutputs < 1 || ctx.numFrames <= 0) return;
        mpc::ScopedDenormalsOff noDenormals;
        Patch p;
        for (int i = 0; i < Count; ++i)
        {
            const float x = get(i);
            p[(size_t)i] = std::isfinite(x) ? x : param(i).def;
        }
        const float rate = (ctx.sampleRate >= 16000.0 && ctx.sampleRate <= 192000.0) ? (float)ctx.sampleRate : 44100.0f;
        if (clearReq_.exchange(false, std::memory_order_acq_rel) || sr_ != rate) startClean(rate, p);
        taps(p);
        if (quiet_ > 0) quiet_ -= ctx.numFrames;

        int ev = 0;
        for (int done = 0; done < ctx.numFrames;)
        {
            if (bufPos_ >= kBase)
            {
                if (fresh_) control(p);
                while (ev < ctx.numMidiEvents && ctx.midi[ev].sampleOffset <= done) handleMidi(ctx.midi[ev++]);
                control(p);
                if (silent_ < (int)(6.0f * sr_) || ctl_.level[Ctl::gain] > 0.0f || nKeys_ > 0) makeTick(ctx, done);
                else for (int i = 0; i < kBase; ++i) bufL_[i] = bufR_[i] = 0.0f;
                bufPos_ = 0;
            }
            const int n = std::min(kBase - bufPos_, ctx.numFrames - done);
            for (int i = 0; i < n; ++i)
            {
                ctx.outputs[0][done + i] = bufL_[bufPos_ + i];
                if (ctx.numOutputs > 1) ctx.outputs[1][done + i] = bufR_[bufPos_ + i];
            }
            bufPos_ += n; done += n;
        }
        while (ev < ctx.numMidiEvents) handleMidi(ctx.midi[ev++]);
        ccMap_.flush(*this);
    }
};

GC_PLUGIN_ENTRY(Sliderz)
