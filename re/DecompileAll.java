// Ghidra headless post-script: decompile every function into one C file.
// usage: analyzeHeadless <proj dir> <name> -import re/work/crema.elf -processor Xtensa:LE:32:default
//        -scriptPath re -postScript DecompileAll.java re/work/ALL.c
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import java.io.*;

public class DecompileAll extends GhidraScript {
    @Override
    public void run() throws Exception {
        String out = getScriptArgs().length > 0 ? getScriptArgs()[0] : "ALL.c";
        DecompInterface d = new DecompInterface();
        d.openProgram(currentProgram);
        int ok = 0, bad = 0;
        try (PrintWriter w = new PrintWriter(new FileWriter(out))) {
            for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
                if (monitor.isCancelled()) break;
                if (f.isExternal() || f.getEntryPoint().getOffset() < 0x3c000000L) continue;
                DecompileResults r = d.decompileFunction(f, 60, monitor);
                w.println("// ==== " + f.getName() + " @ " + f.getEntryPoint() + " size " + f.getBody().getNumAddresses());
                if (r != null && r.decompileCompleted()) { w.println(r.getDecompiledFunction().getC()); ok++; }
                else { w.println("// FAILED: " + (r == null ? "null" : r.getErrorMessage())); bad++; }
            }
        }
        println("decompiled " + ok + " ok, " + bad + " failed -> " + out);
    }
}
