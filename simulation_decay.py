# In /epoch_phase_1/simulation_decay.py
import httpx

def main():
    print("--- SIMULATING THE PASSAGE OF AGES ---")
    httpx.post("http://localhost:8000/admin/run_decay", timeout=30.0)
    print("--- DECAY SIMULATION COMPLETE ---")

if __name__ == "__main__":
    main()