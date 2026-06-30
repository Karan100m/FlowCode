import { motion } from "framer-motion";
import { Play, Code2, Zap, Layers, ArrowRight, Github } from "lucide-react";
import { Button } from "@/components/ui/button";
import { TEST_IDS } from "@/lib/testIds";
import { useAuth } from "@/hooks/useAuth";
import { useNavigate } from "react-router-dom";

function googleSignIn() {
  // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
  const redirectUrl = window.location.origin + "/dashboard";
  window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
}

export default function Landing() {
  const { user } = useAuth();
  const nav = useNavigate();

  return (
    <div className="min-h-screen bg-[#0A0A0A] text-neutral-100 overflow-x-hidden">
      {/* nav */}
      <header className="border-b border-white/5 sticky top-0 z-30 glass">
        <div className="max-w-7xl mx-auto px-6 lg:px-10 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="size-7 rounded-md bg-amber-400 grid place-items-center text-black font-bold">
              <Code2 size={16} />
            </div>
            <span className="font-display font-semibold tracking-tight text-lg">FlowCode<span className="text-amber-400">.</span>ai</span>
          </div>
          <div className="flex items-center gap-3">
            <a href="https://github.com" target="_blank" rel="noreferrer" className="text-neutral-400 hover:text-white transition-colors text-sm hidden sm:flex items-center gap-1.5">
              <Github size={16}/> source
            </a>
            {user ? (
              <Button data-testid={TEST_IDS.landing.signInBtn} onClick={() => nav("/dashboard")} className="bg-amber-400 hover:bg-amber-300 text-black rounded-md font-medium">
                Open dashboard <ArrowRight className="ml-1" size={16}/>
              </Button>
            ) : (
              <Button data-testid={TEST_IDS.landing.signInBtn} onClick={googleSignIn} className="bg-amber-400 hover:bg-amber-300 text-black rounded-md font-medium">
                Sign in
              </Button>
            )}
          </div>
        </div>
      </header>

      {/* hero */}
      <section className="relative">
        <div className="absolute inset-0 grid-bg opacity-40 pointer-events-none" />
        <div className="absolute inset-x-0 top-0 h-[480px] bg-gradient-to-b from-amber-400/[0.06] to-transparent pointer-events-none" />
        <div className="max-w-7xl mx-auto px-6 lg:px-10 pt-24 pb-32 relative">
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, ease: "easeOut" }}
            className="max-w-3xl"
          >
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-white/10 bg-white/[0.03] text-xs text-neutral-400 mb-6">
              <span className="size-1.5 rounded-full bg-amber-400 pulse-amber" />
              Phase 1 · Visual execution engine
            </div>
            <h1 className="font-display text-5xl sm:text-6xl lg:text-7xl tracking-tighter font-bold leading-[0.95]">
              See your code <br/>
              <span className="text-amber-400">execute,</span> not just run.
            </h1>
            <p className="mt-6 text-lg text-neutral-400 max-w-xl leading-relaxed">
              FlowCode AI turns every line of C++ or Python into an animated visual story —
              variables, arrays, call stack, recursion depth and all. Built for interview prep.
            </p>
            <div className="mt-10 flex flex-wrap items-center gap-3">
              <Button
                data-testid={TEST_IDS.landing.heroCta}
                onClick={user ? () => nav("/dashboard") : googleSignIn}
                className="bg-amber-400 hover:bg-amber-300 text-black rounded-md h-11 px-5 font-medium"
              >
                <Play size={16} className="mr-2"/> Start visualising
              </Button>
              <a
                href="#features"
                className="h-11 px-5 inline-flex items-center rounded-md border border-white/10 text-neutral-200 hover:bg-white/[0.04] transition-colors text-sm"
              >
                What it does
              </a>
            </div>
          </motion.div>

          {/* mock preview */}
          <motion.div
            initial={{ opacity: 0, y: 40 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.15, ease: "easeOut" }}
            className="mt-20 relative rounded-2xl border border-white/10 bg-[#0E0E0E] shadow-[0_60px_140px_-40px_rgba(0,0,0,0.8)] overflow-hidden"
          >
            <div className="flex items-center gap-2 px-4 py-3 border-b border-white/5 bg-white/[0.02]">
              <span className="size-2.5 rounded-full bg-white/10" />
              <span className="size-2.5 rounded-full bg-white/10" />
              <span className="size-2.5 rounded-full bg-amber-400/70" />
              <span className="ml-3 font-mono text-xs text-neutral-500">bubble_sort.py — step 14 / 38</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-12 min-h-[360px]">
              <div className="md:col-span-7 p-6 border-r border-white/5 font-mono text-[13px] leading-7">
                <pre className="text-neutral-400">
{`arr = [5, 2, 4, 1, 3]
n = len(arr)
for i in range(n):
`}<span className="bg-amber-400/15 text-amber-200 px-1 rounded-sm border-l-2 border-amber-400 -ml-2 pl-2">    for j in range(0, n - i - 1):</span>{`
        if arr[j] > arr[j + 1]:
            arr[j], arr[j+1] = arr[j+1], arr[j]
print(arr)`}
                </pre>
              </div>
              <div className="md:col-span-5 p-6 space-y-4">
                <div className="label-eyebrow">Variables</div>
                <div className="grid grid-cols-2 gap-2">
                  {["i = 1", "j = 2", "n = 5", "arr.len = 5"].map((v) => (
                    <div key={v} className="rounded-md border border-white/10 bg-white/[0.03] px-3 py-2 font-mono text-xs text-neutral-200">{v}</div>
                  ))}
                </div>
                <div className="label-eyebrow pt-2">Array</div>
                <div className="flex gap-1.5">
                  {[2,4,5,1,3].map((v, idx) => (
                    <motion.div key={idx} layout
                      className={`size-10 grid place-items-center rounded-md font-mono text-sm border ${idx===2||idx===3 ? "border-amber-400 bg-amber-400/10 text-amber-300" : "border-white/10 bg-white/[0.03] text-neutral-300"}`}
                    >{v}</motion.div>
                  ))}
                </div>
                <div className="label-eyebrow pt-2">Call stack</div>
                <div className="space-y-1.5">
                  <div className="rounded-md border border-white/10 bg-white/[0.03] px-3 py-2 font-mono text-xs text-neutral-300">{"for_j → line 4"}</div>
                  <div className="rounded-md border border-white/10 bg-white/[0.03] px-3 py-2 font-mono text-xs text-neutral-400">{"<module> → line 3"}</div>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* features */}
      <section id="features" className="border-t border-white/5">
        <div className="max-w-7xl mx-auto px-6 lg:px-10 py-24 grid md:grid-cols-3 gap-5">
          {[
            { icon: Play, title: "Step-by-step playback", body: "Play, pause, scrub, jump. Every frame is a real execution snapshot." },
            { icon: Layers, title: "Call stack & memory", body: "Watch frames push and pop as recursion deepens. Heap and stack side by side." },
            { icon: Zap, title: "AI Explain a line", body: "Tap any line, get Claude Sonnet 4.5 to break down semantics, complexity and pitfalls." },
          ].map((f, i) => (
            <motion.div key={f.title}
              initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.05, duration: 0.5 }} viewport={{ once: true }}
              className="rounded-xl border border-white/10 bg-white/[0.02] p-6 hover:bg-white/[0.04] transition-colors">
              <f.icon className="text-amber-400" size={18}/>
              <h3 className="font-display text-xl font-semibold mt-4 tracking-tight">{f.title}</h3>
              <p className="text-neutral-400 mt-2 text-sm leading-relaxed">{f.body}</p>
            </motion.div>
          ))}
        </div>
      </section>

      <footer className="border-t border-white/5">
        <div className="max-w-7xl mx-auto px-6 lg:px-10 py-8 text-xs text-neutral-500 flex justify-between">
          <span>© FlowCode AI</span>
          <span className="font-mono">v0.1 · Phase 1 MVP</span>
        </div>
      </footer>
    </div>
  );
}
