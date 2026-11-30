# loop-engineering-for-ai-agents--Manning
Official companion source code for the Manning book "Loop Engineering for AI Agents: Building AI agents that finish the job". Includes chapter-by-chapter Python examples, datasets, tests, and runnable agent implementations.
# Loop Engineering for AI Agents

**Building AI agents that finish the job**

Companion source code for the book *Loop Engineering for AI Agents*, published by Manning Publications.

## About this repository

This repository contains the Python code, examples, datasets, and tests that accompany the book.

Throughout the book, we build and extend a support-desk agent for DataBridge, a fictional data integration product. Each chapter introduces new engineering capabilities while building on the implementation from previous chapters.

## Chapter organization

| Chapter | Topic |
|---|---|
| 1 | The agentic loop (conceptual introduction) |
| 2 | [Your first loop](chapter-02/) |
| 3 | [Loop architectures](chapter-03/) |
| 4 | [Verification and self-correction](chapter-04/) |

Each implementation chapter contains two directories:

- `start/`: The working implementation at the beginning of the chapter.
- `end/`: The implementation after completing the chapter.

Each directory is a self-contained Python project with the source code, examples, supporting data, tests, and setup instructions needed for that chapter.

## Getting started

You will need Python 3.11 or later.

Navigate to the chapter you are reading and follow its README for installation and execution instructions.

Most examples use scripted model responses and simulated product data. These examples can be run without an API key or a live language model.

Chapters that include optional live-model experiments provide separate setup instructions. Running these experiments may incur API charges.

## About the examples

DataBridge, its support tickets, product records, and documentation are fictional and created for teaching purposes.

The examples are designed to demonstrate loop engineering concepts, architectural decisions, failure modes, and engineering tradeoffs. They are not intended to serve as a production-ready support system.
