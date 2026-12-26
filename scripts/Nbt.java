import com.mojang.datafixers.DSL;
import com.mojang.serialization.Dynamic;
import net.minecraft.SharedConstants;
import net.minecraft.nbt.*;
import net.minecraft.server.Bootstrap;
import net.minecraft.util.datafix.DataFixers;
import net.minecraft.util.datafix.fixes.References;
import java.io.*;
import java.nio.file.*;
import java.util.*;

/**
 * Upgrades the tile entity (.nbt) and entity (villager.txt) files of the 1.12 objects with Minecraft's own data fixers.
 * Usage: Nbt [source objects dir] [output objects dir]. Files whose content is part of the block in 26.4 are not written.
 */
public class Nbt {
    static final int V1122 = 1343, V189 = 99;
    /** Keys the data fixers have replaced but leave behind. */
    static final List<String> OLD_KEYS = List.of("Text1", "Text2", "Text3", "Text4", "EntityId", "SkullType", "Rot",
            "Base", "Patterns", "Career", "CareerLevel", "Profession");
    static final Set<String> IN_BLOCK = Set.of("minecraft:flower_pot");

    public static void main(String[] a) throws Exception {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        int now = SharedConstants.getCurrentVersion().dataVersion().version();
        Path src = Path.of(a[0]), out = Path.of(a[1]);
        List<Path> files;
        try (var s = Files.walk(src)) { files = s.filter(Files::isRegularFile).sorted().toList(); }
        for (Path f : files) {
            Path to = out.resolve(src.relativize(f));
            String n = f.getFileName().toString();
            if (n.endsWith(".nbt")) {
                CompoundTag tag = NbtIo.readCompressed(f, NbtAccounter.unlimitedHeap());
                String id = tag.getStringOr("id", "");
                if (IN_BLOCK.contains(id)) continue;
                // Ids without a namespace are those from before 1.11 (MobSpawner with EntityId).
                CompoundTag up = fix(References.BLOCK_ENTITY, tag, id.contains(":") ? V1122 : V189, now);
                if (up.getStringOr("Lock", "x").isEmpty()) up.remove("Lock");
                Files.createDirectories(to.getParent());
                NbtIo.writeCompressed(up, to);
            } else if (n.endsWith(".txt")) {
                CompoundTag tag = TagParser.parseCompoundFully(Files.readString(f));
                tag.putString("id", "minecraft:villager");
                for (Tag r : tag.getCompoundOrEmpty("Offers").getListOrEmpty("Recipes"))
                    for (String k : List.of("buy", "buyB", "sell"))
                        ((CompoundTag) r).getCompound(k).ifPresent(i -> i.putString("id", "minecraft:" + i.getStringOr("id", "")));
                CompoundTag up = fix(References.ENTITY, tag, V1122, now);
                Files.createDirectories(to.getParent());
                Files.writeString(to, up + "\n");
            }
        }
    }

    static CompoundTag fix(DSL.TypeReference type, CompoundTag tag, int from, int to) {
        CompoundTag up = (CompoundTag) DataFixers.getDataFixer().update(type, new Dynamic<>(NbtOps.INSTANCE, tag), from, to).getValue();
        OLD_KEYS.forEach(up::remove);
        return up;
    }
}
