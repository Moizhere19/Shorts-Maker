# AutoReel AI — v0.1
Standalone CPU-only prototype in this fork. Original upstream source remains unchanged.

## Ubuntu dependencies
```sh
sudo apt-get install python3 ffmpeg fonts-dejavu-core
```

## Render a video
Use footage and music for which you have publishing rights.
```sh
python3 autoreel/render.py --video footage.mp4 --music music.mp3 --quote 'Not every ending needs an explanation.' --output output/reel.mp4
```
Output: 1080x1920 H.264/AAC MP4, 30 fps, 12 seconds by default. Existing files are not overwritten. CPU threads are limited to two. No network requests or social credentials required.

## Roadmap
- [x] Local renderer prototype
- [ ] Batch generation with original quote history and media licensing metadata
- [ ] Five text styles and aesthetic footage/music selection
- [ ] Daily scheduling, review dashboard and deployment
- [ ] Official platform API integrations after account approval

## Deployment notes
Do not clone the entire multi-gigabyte media library onto the production server just to run this prototype. Fetch the autoreel directory or use a sparse checkout with blob filtering. Test in an isolated directory, leaving existing n8n, API and Tailscale services untouched. No production deployment has been performed. Local prototype was previously tested with synthetic media, not actual licensed aesthetic footage. Verify individual media rights before publication.
