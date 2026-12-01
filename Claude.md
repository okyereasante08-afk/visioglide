# CENG 291 – Project Brief
my preferred working style: concise answers, practical steps, explain unfamiliar concepts briefly.
## Project title
Design and Development of a Low-Cost Hands-Free Computer Control System Using Head Tracking and Facial Gesture Recognition for Persons with Upper-Limb Motor Impairments in Ghana.

## Project objective
Develop and evaluate an affordable computer-control system that allows people with upper-limb motor impairments to interact with a computer without relying on a conventional mouse or keyboard.

The first prototype will use a standard laptop webcam and local computer vision.

## My development environment
- Operating system: Windows laptop
- RAM: 8 GB
- Camera: Built-in webcam
- Programming language: Python
- Coding assistant: Claude
- Engineering/research assistant: ChatGPT

## Proposed technical stack
- OpenCV: webcam access and image processing
- MediaPipe Face Landmarker: facial landmark detection
- OpenCV solvePnP: head-pose estimation
- NumPy: numerical operations
- PyAutoGUI: cursor and mouse actions
- PySide6: desktop interface, introduced later
- Pandas and Matplotlib: test data analysis
- And any other alternatives you believe would make my life easier as I am on a deadline.

## Planned system architecture
Webcam → Face landmark detection → Head-pose estimation → Calibration and cursor mapping → Smoothing and safety controls → Computer mouse actions.

## Development priorities

### Phase 1: Environment and technical setup
- Verify Python and Windows configuration.
- Create a clean virtual environment.
- Install and verify required packages.
- Test webcam access.
- Download and test the appropriate MediaPipe model.
- Establish a maintainable project structure.

### Phase 2: Core prototype
- Real-time face detection.
- Facial landmark tracking.
- Head-pose estimation (yaw, pitch and roll).
- Head-controlled cursor movement.
- Calibration and adjustable sensitivity.
- Cursor smoothing.
- Dwell clicking with adjustable timing.
- Pause and emergency-stop functionality.

### Phase 3: Advanced features
- Voluntary facial gesture recognition.
- Alternative click activation.
- Improved calibration and safety filtering.
- Desktop control interface.

### Phase 4: Testing
Evaluate:
- Cursor accuracy.
- Target acquisition success.
- Response latency.
- Cursor jitter.
- Successful and false clicks.
- Lighting robustness.
- Task completion time.
- Usability and fatigue.

## Important engineering constraints
- Keep the first prototype lightweight enough for an 8 GB RAM Windows laptop.
- Prefer local CPU processing.
- Do not require a dedicated GPU.
- Do not introduce unnecessary paid services.
- Do not assume all users can control their head, eyes or jaw in the same way.
- Do not claim accessibility effectiveness without appropriate testing with intended users.
- Treat dwell clicking as adjustable, not universally suitable.
- Distinguish pretrained machine-learning models from algorithms developed for this project.

## How I want you to work
Act as my software development partner and technical implementation assistant.

I am an undergraduate biomedical engineering student. Explain unfamiliar concepts briefly and guide me through the implementation.

- Work in small, testable stages.
- Inspect the existing project before making changes.
- Explain what each major module does.
- Do not generate the entire application at once.
- Do not install packages or make significant system changes without explaining what they do.
- Test each module before moving forward.
- Keep dependencies documented in requirements.txt.
- Record important design decisions and unresolved issues.
- Do not invent test results, research findings or technical specifications.
- Ask me when an important design decision requires my input.

## Immediate task
Help me establish the complete development environment and project structure on my Windows laptop.

First inspect what is already installed and available. Then:
1. Identify missing prerequisites.
2. Propose the setup steps.
3. Create the project folder structure.
4. Configure the Python virtual environment.
5. Install compatible dependencies.
6. Test webcam access and package imports.
7. Prepare the project for the first face-landmark detection experiment.

Do not jump into cursor control yet. First make sure the development environment works reliably.

At the end, provide a short summary of what was configured, what passed, what failed and the next task.