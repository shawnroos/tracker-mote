#pragma once

namespace bow {
// Approximate peak centres from OctetViolins (see README and license).
// Width is fractional bandwidth; broaden unresolved peaks for moving notes.
// Gains and polarity are voicing choices, not measured microphone phase.
struct Peak { float hz, width, level; };
struct Wood {
    float loss, bed; // peak bandwidth scale and broad radiation level
    float length, width; // effective internal dimensions (m)
    float vent, trim; // signed port radiation and wet level compensation
    Peak low[6], upper[16];
};

constexpr Wood bassWood = {1.f, 1.32f, 1.08f, .63f, -.72f, .76f,
    {{83,.061f,.93f}, {92,.047f,.82f}, {151,.045f,.77f},
     {191,.042f,.81f}, {206,.039f,1.31f}, {257,.031f,1.34f}},
    {{306,.032f,1.2f}, {353,.035f,.95f}, {381,.038f,1.56f}, {431,.033f,-.66f},
     {482,.031f,1.39f}, {509,.026f,1.09f}, {545,.029f,1.84f}, {573,.049f,.89f},
     {608,.035f,1.77f}, {670,.041f,1.1f}, {720,.033f,.96f}, {842,.024f,.93f},
     {964,.032f,.73f}, {1410,.029f,.55f}, {1717,.033f,.64f}, {2117,.027f,.75f}}
};
constexpr Wood celloWood = {.69f, 1.06f, .735f, .425f, -.82f, .57f,
    {{83,.071f,1.17f}, {143,.055f,1.26f}, {168,.049f,.93f},
     {295,.043f,1.33f}, {322,.032f,1.14f}, {378,.039f,1.48f}},
    {{241,.039f,.98f}, {401,.052f,1.03f}, {484,.041f,1.07f}, {588,.027f,1.7f},
     {633,.032f,1.25f}, {692,.031f,1.93f}, {770,.022f,-.68f}, {797,.026f,1.12f},
     {902,.043f,2.37f}, {934,.022f,1.47f}, {1152,.023f,1.86f}, {1274,.028f,1.03f},
     {1417,.031f,1.34f}, {1914,.036f,1.06f}, {2099,.023f,.86f}, {3023,.027f,1.71f}}
};
constexpr Wood violaWood = {.78f, 1.13f, .414f, .242f, -.76f, .75f,
    {{182,.051f,1.52f}, {283,.043f,1.48f}, {353,.049f,1.32f},
     {491,.034f,-.39f}, {559,.061f,.87f}, {616,.046f,1.08f}},
    {{689,.038f,1.55f}, {752,.036f,1.73f}, {791,.034f,2.12f}, {856,.055f,1.62f},
     {1019,.038f,1.01f}, {1124,.037f,1.8f}, {1323,.031f,1.66f}, {1466,.052f,-.72f},
     {1604,.039f,1.74f}, {1802,.026f,1.48f}, {2023,.039f,1.49f}, {2238,.025f,1.38f},
     {2428,.022f,1.48f}, {2743,.026f,1.71f}, {2863,.029f,1.65f}, {3062,.026f,1.36f}}
};
constexpr Wood violinWood = {.65f, 1.09f, .356f, .205f, .19f, .88f,
    {{276,.057f,1.03f}, {388,.042f,.74f}, {436,.025f,-.31f},
     {497,.055f,1.25f}, {685,.046f,.52f}, {864,.046f,1.48f}},
    {{806,.043f,.92f}, {903,.058f,2.11f}, {1038,.055f,1.71f}, {1112,.032f,2.15f},
     {1195,.045f,1.97f}, {1362,.051f,1.13f}, {1677,.024f,.9f}, {2038,.039f,1.09f},
     {2383,.029f,-.64f}, {2478,.027f,1.2f}, {2938,.026f,1.28f}, {3082,.024f,1.76f},
     {3351,.042f,1.28f}, {3803,.043f,2.18f}, {4194,.021f,1.61f}, {4572,.029f,1.3f}}
};
} // namespace bow
