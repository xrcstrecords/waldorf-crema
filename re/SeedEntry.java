// Ghidra pre-script: mark a function at every 4-byte aligned Xtensa `entry a1,N` in code sections
// (bytes 36 x1 xx). Auto analysis alone misses many windowed-ABI functions reached only through
// vtables or literals. The same method found 2,402 functions in the Protein firmware (BANE notes).
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.mem.*;

public class SeedEntry extends GhidraScript {
    @Override
    public void run() throws Exception {
        int n = 0;
        for (MemoryBlock b : currentProgram.getMemory().getBlocks()) {
            if (!b.isExecute() || !b.isInitialized()) continue;
            String nm = b.getName();
            if (nm.startsWith(".rom")) continue;
            byte[] d = new byte[(int) b.getSize()];
            b.getBytes(b.getStart(), d);
            long base = b.getStart().getOffset();
            for (int i = (int) ((4 - base % 4) % 4); i + 3 <= d.length; i += 4) {
                if ((d[i] & 0xff) == 0x36 && (d[i + 1] & 0x0f) == 0x01) {
                    Address a = b.getStart().add(i);
                    if (getFunctionAt(a) == null) { disassemble(a); if (createFunction(a, null) != null) n++; }
                }
            }
        }
        println("seeded " + n + " functions at entry instructions");
    }
}
