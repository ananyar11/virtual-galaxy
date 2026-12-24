# Demo video clips

Put campus video clips here (`.mp4`, `.mov`, `.avi`, `.mkv`, `.webm`). Then run, with the backend running:

```powershell
cd backend; .\.venv\Scripts\python scripts\demo_setup.py --start
```

Each clip becomes its own camera with zones and rules for that location. **The filename picks the location:**

| Put this word in the filename | Camera created | What it watches for |
|---|---|---|
| `library` | Library reading hall | presence after 10 PM closing, unattended bags, running |
| `hostel` | Girls' hostel gate | entry after the 10 PM curfew, loitering |
| `parking` | Main parking lot | presence 10 PM–6 AM, loitering |
| `corridor` / `exam` | Exam hall corridor | gatherings over 4 during exams, running |
| `lab` | Computer lab B-204 | entry outside Mon–Sat 8 AM–6 PM |
| `gate` / `turnstile` | Main gate turnstiles | entry 10 PM–6 AM, loitering, abandoned bags |
| `walkway` / `lawn` / `road` | Inner campus road | vehicles in a pedestrian-only zone, abandoned bags |
| `stair` | Staircase B | running, crowding |
| `canteen` | Canteen | crowds over 8, forgotten bags |
| `server` | Server room | any entry |
| `workshop` / `factory` | Mechanical workshop | after-hours entry, running near machines |

Clips with other names get the unused locations in order. Run `scripts\demo_setup.py --list` to see the zones.
Add `--webcam` to also add your laptop webcam as a live camera.

## Where to get clips

1. **Record your own (best for the interview).** 20–60 s on a phone held still at head height, looking along a corridor, gate or parking area. Act out the rule: walk in and stand still, leave a bag and walk away, run past, park a bike on the walkway. Ask the people in the clip for permission first.
2. **Free stock footage.** Pexels and Pixabay have free-licence clips of people in libraries, corridors, parking lots and streets. Search for "cctv", "people walking corridor", "parking lot night".
3. **Research datasets.** VIRAT (parking lots and vehicles) and the UCF-Crime and RWF-2000 datasets are for non-commercial research only. Read their licences before using them in a product demo.

The 7 clips below are included in the repository (about 9 MB), so the full demo works right after cloning. Clips you add yourself are picked up the same way.

## Clips currently in this folder

Free clips from Pexels (Pexels licence: free to use, no attribution required), downloaded at 640 px wide:

| File | Pexels video | Camera it becomes |
|---|---|---|
| canteen.mp4 | 6390319 students eating at a cafeteria | Canteen |
| corridor_exam.mp4 | 8198509 college students walking in the hallway | Exam hall corridor |
| gate_entrance.mp4 | 7251031 man entering a metro station | Main gate turnstiles |
| hostel_gate_night.mp4 | 8101849 couple walking at night | Girls' hostel gate |
| library_reading.mp4 | 9198104 man and woman reading books at the library | Library reading hall |
| stairs_running.mp4 | 3191915 three women jogging down stairs | Staircase B |
| walkway_road.mp4 | 5977704 high-angle shot of a police car on a road | Inner campus road |
