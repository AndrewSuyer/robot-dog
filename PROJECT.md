# Robot dog project

I have a toy robot dog and two cameras (a GoPro-like sports camera and a dashcam) and I
want to build a system for controlling the dog using code, and eventually, use a machine
learning model to have the dog path-find around a room.

## Desired deliverables (my initial ideas)

Here are a list of my goals in no particular order:
- Ability to stream camera feeds to a computer, wired or wirelessly, ideally without
  having to put an SD card into the camera.
- Simulation for each of the pieces of hardware, so all software can be testing against
  the simulation before being testing on the real hardware.
- Software library for controlling the robot dog, spanning low-level movement (e.g., move
  one joint to a particular position) to high-level movement (e.g., move forward, turn left
  90 degrees).
- Software program for controlling the robot, basically a client for using functionality
  of the software library. I should be able move individual joints and move the robot
  around using arrow keys (similar to what I would be able to do with the controller).
- Machine learning system that uses camera feeds to to make the robot behave
  intelligently. Some example features would be: movement planning through a room with
  obstacles, responding to a person point in a direction or giving hand signals.
- Listen to voice commands (e.g., "sit", "pee", "shut up!", "guard", "shake buttocks")

## Hardware

The three pieces of hardware that I currently have are explained in detail in the
following documents:
- [Atlas AI robotic dog](./docs/hardware/atlas-ai-robotic-dog.md)
- [4k Sports Action camera](./docs/hardware/4k-sports-action-camera.md)
- [4 lens dash cam](./docs/hardware/4-lens-dash-cam.md)

All three of these products are cheap, mass manufactured products made in China, so expect
very poor quality.

If necessary, I am willing to buy additional cheap hardware to make the project goals
possible, such as wiring, tape, etc.

## Project setup and code management

All software dependencies should be managed declaratively using the Nix flake devshell and
programming language specific package managers. A user should be able to install all the
dependencies they need using `nix develop` and minimal language specific commands (e.g.,
`uv run ...`, `npm install`, etc.).

Use this repository to store all of your work, including all research findings, code and
tests. You may structure this repository however you please. You are the owner of
everything in this directory and may create, edit, or delete any files within, so long as
it does not affect other directories on this machine. This repository is managed by git,
so make use of git features wisely (e.g., work with sub-agents in separate worktrees).

Additionally, I would like you to document your process in a log book as markdown
documents. Since you will be working largely on your own, it would be nice for me to be
able to read through the decisions you made and why. One document per about every hour of
continuous work seems about right. These documents do not need to be overly detailed, just
something I can read to understand what you have done. You can also use it for goal
planning.

