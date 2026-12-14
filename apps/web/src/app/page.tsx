export default function HomePage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col justify-center px-6 py-16">
      <div className="mb-4 inline-flex w-fit items-center gap-2 rounded-full border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-xs font-medium text-amber-300">
        Simulated environment — no production systems are modified
      </div>
      <h1 className="text-4xl font-bold tracking-tight text-slate-50 sm:text-5xl">
        Investigate with evidence. Remediate with proof.
      </h1>
      <p className="mt-4 max-w-2xl text-base text-slate-300">
        AegisOps is a stateful AI SRE platform with parallel evidence collectors,
        isolated differential patch verification, and hash-bound human approval gates.
      </p>
    </main>
  );
}
