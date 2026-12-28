Run ``make models`` to list which all models can be run. The standard make targets, like ``make text2img``, default to DirectML, using local GPU.

For real use, invoke the scripts directly,
``
    python3 -m gen run text2img   --prompt "a red fox in snow" --steps 25 --seed 42 --output fox.png
    python3 -m gen run img2img    --prompt "oil painting" --input fox.png --strength 0.6
    python3 -m gen run text2video --prompt "waves at sunset" --frames 16 --output waves.mp4
``

-m flag, means run module, meaning run gen/__main__.py

This again defaults to DirectML... --model arg can be used to specify other model. 

**Running on E2E**

