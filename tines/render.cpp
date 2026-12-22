// Batch mono renderer for comparing two revisions against the same strikes.
#include <engine.h>  // Select the revision explicitly with -I, not this file’s directory.
#include <cstdio>

int main() {
    int note, velocity;
    while (std::scanf("%d %d", &note, &velocity) == 2) {
        tines::Voice v;
        v.set(tines::Tremolo, 0);
        v.strike(note, velocity / 127.f);
        float left[tines::block], right[tines::block];
        for (int i = 0; i < 3 * tines::rate; i += tines::block) {
            v.render(left, right);
            int n = std::min(3 * tines::rate - i, tines::block);
            if (int(std::fwrite(left, sizeof(float), n, stdout)) != n) return 1;
        }
    }
}
