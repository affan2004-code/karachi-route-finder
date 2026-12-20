 🚌 Karachi Route Finder

A desktop app (Python + Tkinter) that helps commuters in Karachi find which bus to take, what time it leaves, and where it starts from.

#Features
- Trip planner with 3 options: fastest, fewest changes, or leave later
- Bus timings, starting stop and where to change buses
- Interactive map with an animated route
- Live departure board for any stop
- Autocomplete search for stops
- Explore every stop reachable within 1, 2 or 3 buses

#DSA used
- Graph (adjacency list) for the bus network
- Trie for stop-name autocomplete
- Dijkstra with a min-heap for time-dependent routing
- Binary search to find the next departure
- Heap-based k-way merge for the live board
- BFS for reachable stops

#How to run
Needs Python 3.8+. No extra libraries. Keep both files in the same folder.

```
python route_finder_app.py
```

On Ubuntu you may need: `sudo apt install python3-tk`

# Note
Stops are real Karachi areas, but bus numbers, route order and timings are sample data in `route_engine.py`. Replace `STOPS` and `ROUTES` with real data to use the app for real.

#Screenshots
<img width="1366" height="720" alt="Screenshot 2026-12-20 190434" src="https://github.com/user-attachments/assets/3b050447-9373-4652-8ee0-90eff609e170" />
<img width="1366" height="720" alt="Screenshot 2026-12-20 190601" src="https://github.com/user-attachments/assets/0783b3c5-06fc-4f25-a8c8-32b78283c6e3" />
<img width="1366" height="720" alt="Screenshot 2026-12-20 190640" src="https://github.com/user-attachments/assets/d13fce1d-b89c-46b6-a93d-b8ab3757dad9" />
<img width="1366" height="720" alt="Screenshot 2026-12-20 190657" src="https://github.com/user-attachments/assets/ea64c8a3-10cf-456a-90fa-1f31c9328a91" />
<img width="1366" height="720" alt="Screenshot 2026-12-20 190717" src="https://github.com/user-attachments/assets/ee0c0b94-5581-4ca2-9de7-28adb826f94d" />
<img width="1366" height="720" alt="Screenshot 2026-12-20 190724" src="https://github.com/user-attachments/assets/2c97ecd8-04d4-4bb4-82c7-8fa490cadf21" />
<img width="1366" height="720" alt="Screenshot 2026-12-20 190752" src="https://github.com/user-attachments/assets/c4da83aa-355a-433b-9989-91dd73ecd731" />
