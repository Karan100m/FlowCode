import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { Plus, LogOut, Trash2, ChevronRight, Code2, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter,
} from "@/components/ui/dialog";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { toast } from "sonner";
import { useAuth } from "@/hooks/useAuth";
import { listProjects, createProject, deleteProject, listDemos } from "@/lib/api";
import { TEST_IDS } from "@/lib/testIds";

const LANGS = [
  { id: "python", label: "Python", active: true },
  { id: "cpp", label: "C++", active: true },
  { id: "java", label: "Java", active: false },
  { id: "javascript", label: "JavaScript", active: false },
];

const STARTER = {
  python: "arr = [5, 2, 4, 1, 3]\nn = len(arr)\nfor i in range(n):\n    for j in range(0, n - i - 1):\n        if arr[j] > arr[j + 1]:\n            arr[j], arr[j + 1] = arr[j + 1], arr[j]\nprint(arr)\n",
  cpp: "#include <vector>\n#include <iostream>\nusing namespace std;\n\nint main() {\n    vector<int> v = {2, 7, 11, 15};\n    int target = 9;\n    return 0;\n}\n",
};

export default function Dashboard() {
  const nav = useNavigate();
  const { user, logout } = useAuth();
  const [projects, setProjects] = useState([]);
  const [demos, setDemos] = useState([]);
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [language, setLanguage] = useState("python");
  const [loading, setLoading] = useState(true);

  const refresh = async () => {
    try {
      const [p, d] = await Promise.all([listProjects(), listDemos()]);
      setProjects(p); setDemos(d);
    } catch (e) {
      toast.error("Failed to load projects");
    } finally { setLoading(false); }
  };
  useEffect(() => { refresh(); }, []);

  const create = async () => {
    if (!name.trim()) { toast.error("Pick a name"); return; }
    try {
      const proj = await createProject({ name: name.trim(), language, code: STARTER[language] || "" });
      setOpen(false); setName("");
      nav(`/workspace/${proj.project_id}`);
    } catch { toast.error("Could not create project"); }
  };

  const remove = async (id) => {
    try { await deleteProject(id); setProjects(p => p.filter(x => x.project_id !== id)); }
    catch { toast.error("Delete failed"); }
  };

  return (
    <div data-testid={TEST_IDS.dashboard.container} className="min-h-screen bg-[#0A0A0A] text-neutral-100">
      <header className="border-b border-white/5">
        <div className="max-w-6xl mx-auto px-6 lg:px-10 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="size-7 rounded-md bg-amber-400 grid place-items-center text-black"><Code2 size={16}/></div>
            <span className="font-display font-semibold tracking-tight text-lg">FlowCode<span className="text-amber-400">.</span>ai</span>
          </div>
          <div className="flex items-center gap-3">
            {user?.picture && <img src={user.picture} alt="" className="size-8 rounded-full border border-white/10"/>}
            <div className="text-sm text-neutral-300 hidden sm:block">{user?.name}</div>
            <Button data-testid={TEST_IDS.dashboard.logoutBtn} variant="ghost" onClick={async () => { await logout(); nav("/"); }} className="text-neutral-400 hover:text-white hover:bg-white/5">
              <LogOut size={16}/>
            </Button>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-6 lg:px-10 py-12 space-y-12">
        {/* Projects */}
        <section>
          <div className="flex items-end justify-between mb-6">
            <div>
              <div className="label-eyebrow mb-2">Your projects</div>
              <h1 className="font-display text-3xl sm:text-4xl font-bold tracking-tight">Workspaces</h1>
            </div>
            <Dialog open={open} onOpenChange={setOpen}>
              <DialogTrigger asChild>
                <Button data-testid={TEST_IDS.dashboard.newProjectBtn} className="bg-amber-400 hover:bg-amber-300 text-black rounded-md font-medium">
                  <Plus size={16} className="mr-1"/> New project
                </Button>
              </DialogTrigger>
              <DialogContent className="bg-[#141414] border-white/10 text-neutral-100">
                <DialogHeader><DialogTitle className="font-display tracking-tight">Create a project</DialogTitle></DialogHeader>
                <div className="space-y-4 pt-2">
                  <div>
                    <label className="label-eyebrow">Name</label>
                    <Input data-testid="create-project-name" autoFocus value={name} onChange={e => setName(e.target.value)} placeholder="bubble-sort-walkthrough" className="bg-white/5 border-white/10 mt-1.5"/>
                  </div>
                  <div>
                    <label className="label-eyebrow">Language</label>
                    <Select value={language} onValueChange={setLanguage}>
                      <SelectTrigger data-testid="create-project-lang" className="bg-white/5 border-white/10 mt-1.5"><SelectValue/></SelectTrigger>
                      <SelectContent className="bg-[#141414] border-white/10 text-neutral-100">
                        {LANGS.map(l => (
                          <SelectItem key={l.id} value={l.id} disabled={!l.active}>
                            {l.label}{!l.active && <span className="text-neutral-500 ml-2 text-xs">soon</span>}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                </div>
                <DialogFooter>
                  <Button data-testid="create-project-submit" onClick={create} className="bg-amber-400 hover:bg-amber-300 text-black rounded-md">Create</Button>
                </DialogFooter>
              </DialogContent>
            </Dialog>
          </div>

          {loading ? (
            <div className="text-neutral-500 font-mono text-sm">loading…</div>
          ) : projects.length === 0 ? (
            <div className="rounded-xl border border-dashed border-white/10 bg-white/[0.02] p-12 text-center">
              <div className="font-display text-xl font-semibold">No projects yet</div>
              <p className="text-neutral-400 mt-1 text-sm">Create your first project or jump straight into a demo below.</p>
            </div>
          ) : (
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {projects.map((p) => (
                <motion.div key={p.project_id} layout
                  data-testid={TEST_IDS.dashboard.projectCard(p.project_id)}
                  className="group rounded-xl border border-white/10 bg-white/[0.02] hover:bg-white/[0.04] p-5 transition-colors"
                >
                  <div className="flex items-start justify-between">
                    <div>
                      <div className="font-display text-lg font-semibold tracking-tight">{p.name}</div>
                      <div className="font-mono text-xs text-neutral-500 mt-1">{p.language}</div>
                    </div>
                    <button onClick={() => remove(p.project_id)} data-testid={TEST_IDS.dashboard.deleteProjectBtn(p.project_id)}
                      className="text-neutral-500 hover:text-red-400 transition-colors">
                      <Trash2 size={16}/>
                    </button>
                  </div>
                  <button onClick={() => nav(`/workspace/${p.project_id}`)} data-testid={TEST_IDS.dashboard.openProjectBtn(p.project_id)}
                    className="mt-6 inline-flex items-center text-sm text-amber-300 hover:text-amber-200 transition-colors font-medium">
                    Open <ChevronRight size={16}/>
                  </button>
                </motion.div>
              ))}
            </div>
          )}
        </section>

        {/* Demos */}
        <section>
          <div className="flex items-center gap-2 mb-6">
            <Sparkles size={16} className="text-amber-400"/>
            <div className="label-eyebrow">Try a demo</div>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {demos.map((d) => (
              <button key={d.id}
                data-testid={TEST_IDS.dashboard.demoBtn(d.id)}
                onClick={() => nav(`/workspace?demo=${d.id}`)}
                className="text-left rounded-xl border border-white/10 bg-white/[0.02] hover:border-amber-400/40 hover:bg-amber-400/[0.04] p-5 transition-all">
                <div className="font-display text-lg font-semibold tracking-tight">{d.title}</div>
                <div className="font-mono text-xs text-neutral-500 mt-1">{d.language} · {d.steps} steps</div>
                <div className="mt-4 text-amber-300 text-sm font-medium inline-flex items-center">Run demo <ChevronRight size={14}/></div>
              </button>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
