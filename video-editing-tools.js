/**
 * Video Editing Tools — Anthropic SDK Integration
 *
 * Defines Claude API tool schemas and an agentic runner for video editing
 * using FFmpeg. Invoke with:
 *
 *   node video-editing-tools.js "trim input.mp4 from 0:01:30 to 0:02:15"
 */

import Anthropic from "@anthropic-ai/sdk";
import { execSync, spawnSync } from "child_process";
import { existsSync, statSync, writeFileSync } from "fs";
import path from "path";

// ─── Preflight check ─────────────────────────────────────────────────────────

function checkDependency(bin) {
  const r = spawnSync(bin, ["-version"], { encoding: "utf8" });
  if (r.error || r.status !== 0) {
    console.error(`ERROR: '${bin}' not found. Install FFmpeg:\n` +
      "  Ubuntu/Debian: sudo apt install ffmpeg\n" +
      "  macOS:         brew install ffmpeg\n" +
      "  Windows:       https://ffmpeg.org/download.html");
    process.exit(1);
  }
}

checkDependency("ffmpeg");
checkDependency("ffprobe");

// ─── Tool definitions ────────────────────────────────────────────────────────

const TOOLS = [
  {
    name: "run_ffmpeg",
    description:
      "Execute an FFmpeg command for video/audio editing. Use this as the primary " +
      "tool for all video operations. Always validate the command is safe before running.",
    input_schema: {
      type: "object",
      properties: {
        args: {
          type: "array",
          items: { type: "string" },
          description:
            "FFmpeg arguments (excluding the 'ffmpeg' binary itself). " +
            "Example: ['-i', 'input.mp4', '-ss', '00:01:30', '-t', '45', '-c', 'copy', 'output.mp4']",
        },
        description: {
          type: "string",
          description: "Human-readable description of what this command does.",
        },
      },
      required: ["args", "description"],
      additionalProperties: false,
    },
  },
  {
    name: "probe_video",
    description:
      "Inspect a video/audio file with ffprobe and return its metadata " +
      "(streams, duration, codec, resolution, bitrate, fps). " +
      "Always probe input files before editing to confirm format details.",
    input_schema: {
      type: "object",
      properties: {
        file_path: {
          type: "string",
          description: "Path to the media file to inspect.",
        },
      },
      required: ["file_path"],
      additionalProperties: false,
    },
  },
  {
    name: "list_media_files",
    description:
      "List media files in a directory filtered by extension. " +
      "Useful for discovering input files before editing.",
    input_schema: {
      type: "object",
      properties: {
        directory: {
          type: "string",
          description: "Directory path to search (default: current directory).",
        },
        extensions: {
          type: "array",
          items: { type: "string" },
          description:
            "File extensions to include, e.g. ['mp4', 'mov', 'avi', 'mkv', 'webm']. " +
            "Omit for all common media types.",
        },
      },
      required: [],
      additionalProperties: false,
    },
  },
  {
    name: "write_concat_file",
    description:
      "Write an FFmpeg concat demuxer file listing video clips in order. " +
      "Required before concatenating multiple files with run_ffmpeg.",
    input_schema: {
      type: "object",
      properties: {
        file_paths: {
          type: "array",
          items: { type: "string" },
          description: "Ordered list of video file paths to concatenate.",
        },
        output_path: {
          type: "string",
          description: "Where to write the concat list file, e.g. 'filelist.txt'.",
        },
      },
      required: ["file_paths", "output_path"],
      additionalProperties: false,
    },
  },
];

// ─── Tool implementations ────────────────────────────────────────────────────

/**
 * Safety check: block dangerous shell metacharacters and path traversal.
 */
function sanitizeArgs(args) {
  const dangerous = /[;&|`$><\\]/;
  for (const arg of args) {
    if (dangerous.test(arg)) {
      throw new Error(`Unsafe character detected in arg: ${arg}`);
    }
    if (arg.includes("..")) {
      throw new Error(`Path traversal detected in arg: ${arg}`);
    }
  }
}

function runFfmpeg({ args, description }) {
  sanitizeArgs(args);
  console.error(`[ffmpeg] ${description}`);
  console.error(`[ffmpeg] ffmpeg ${args.join(" ")}`);

  const result = spawnSync("ffmpeg", ["-hide_banner", "-y", ...args], {
    encoding: "utf8",
    maxBuffer: 10 * 1024 * 1024,
  });

  if (result.error) throw result.error;

  const output = [result.stdout, result.stderr].filter(Boolean).join("\n");

  if (result.status !== 0) {
    // Extract the last 40 lines of stderr — FFmpeg error messages are at the end
    const lines = (result.stderr || "").split("\n");
    const tail = lines.slice(-40).join("\n");
    return { success: false, exit_code: result.status, error: tail };
  }

  // Detect output file from args and report its size
  const outputFile = [...args].reverse().find(
    (a) => !a.startsWith("-") && /\.(mp4|mov|mkv|webm|avi|mp3|aac|wav|gif|png|jpg)$/i.test(a)
  );
  let fileInfo = null;
  if (outputFile && existsSync(outputFile)) {
    const stat = statSync(outputFile);
    fileInfo = { path: outputFile, size_bytes: stat.size, size_mb: (stat.size / 1_048_576).toFixed(2) };
  }

  return { success: true, exit_code: 0, output: output.slice(-2000), output_file: fileInfo };
}

function probeVideo({ file_path }) {
  if (!existsSync(file_path)) {
    return { error: `File not found: ${file_path}` };
  }
  try {
    const raw = execSync(
      `ffprobe -v quiet -print_format json -show_streams -show_format "${file_path}"`,
      { encoding: "utf8", maxBuffer: 5 * 1024 * 1024 }
    );
    const data = JSON.parse(raw);
    const fmt = data.format || {};
    const streams = (data.streams || []).map((s) => ({
      index: s.index,
      type: s.codec_type,
      codec: s.codec_name,
      width: s.width,
      height: s.height,
      fps: s.r_frame_rate,
      duration: s.duration,
      bit_rate: s.bit_rate,
      channels: s.channels,
      sample_rate: s.sample_rate,
    }));
    return {
      file: file_path,
      format: fmt.format_name,
      duration_s: parseFloat(fmt.duration || 0).toFixed(2),
      size_bytes: parseInt(fmt.size || 0),
      bit_rate: fmt.bit_rate,
      streams,
    };
  } catch (err) {
    return { error: err.message };
  }
}

function listMediaFiles({ directory = ".", extensions = [] }) {
  const defaultExts = ["mp4", "mov", "avi", "mkv", "webm", "m4v", "flv", "wmv",
                       "mp3", "aac", "wav", "flac", "m4a", "ogg", "opus", "gif"];
  const exts = extensions.length ? extensions : defaultExts;
  try {
    const result = spawnSync("find", [
      directory, "-maxdepth", "3", "-type", "f",
      "(", ...exts.flatMap((e, i) => (i === 0 ? ["-iname", `*.${e}`] : ["-o", "-iname", `*.${e}`])), ")",
    ], { encoding: "utf8" });
    const files = (result.stdout || "").trim().split("\n").filter(Boolean);
    return { directory, count: files.length, files };
  } catch (err) {
    return { error: err.message };
  }
}

function writeConcatFile({ file_paths, output_path }) {
  // Validate paths
  const lines = file_paths.map((p) => {
    if (p.includes("'")) throw new Error(`Single quote in path: ${p}`);
    return `file '${path.resolve(p)}'`;
  });
  const content = lines.join("\n") + "\n";
  try {
    writeFileSync(output_path, content, "utf8");
    return { success: true, path: output_path, entries: file_paths.length, content };
  } catch (err) {
    return { success: false, error: err.message };
  }
}

function executeTool(name, input) {
  switch (name) {
    case "run_ffmpeg":        return runFfmpeg(input);
    case "probe_video":       return probeVideo(input);
    case "list_media_files":  return listMediaFiles(input);
    case "write_concat_file": return writeConcatFile(input);
    default:                  return { error: `Unknown tool: ${name}` };
  }
}

// ─── Agentic loop ────────────────────────────────────────────────────────────

async function runVideoEditor(task) {
  const client = new Anthropic();

  const system = `You are an expert video editor powered by FFmpeg.

When given a video editing task:
1. Probe any input files first with probe_video to understand the source format.
2. Choose the appropriate FFmpeg command(s) from your expertise.
3. Execute with run_ffmpeg using safe, well-formed arguments.
4. Report the output file path, size, and key specs when done.

Safety rules:
- Never use shell metacharacters (;, |, &, \`, $, >, <) in args arrays.
- Never access files outside the current working directory.
- Always use -y to overwrite outputs without prompting.
- Use -hide_banner to keep output clean (already added automatically).

Quality defaults unless the user specifies:
- Video codec: libx264, CRF 22, preset slow
- Audio codec: aac, bitrate 192k
- Container: MP4`;

  const messages = [{ role: "user", content: task }];

  console.error(`\n[video-editor] Task: ${task}\n`);

  for (let turn = 0; turn < 20; turn++) {
    const response = await client.messages.create({
      model: "claude-opus-4-6",
      max_tokens: 4096,
      thinking: { type: "adaptive" },
      system,
      tools: TOOLS,
      messages,
    });

    // Print any text output
    for (const block of response.content) {
      if (block.type === "text") {
        console.log(block.text);
      }
    }

    if (response.stop_reason === "end_turn") break;
    if (response.stop_reason !== "tool_use") break;

    messages.push({ role: "assistant", content: response.content });

    const toolResults = [];
    for (const block of response.content) {
      if (block.type !== "tool_use") continue;
      console.error(`\n[tool] ${block.name}(${JSON.stringify(block.input)})`);
      let result;
      try {
        result = executeTool(block.name, block.input);
      } catch (err) {
        result = { error: err.message };
      }
      console.error(`[tool] → ${JSON.stringify(result).slice(0, 300)}`);
      toolResults.push({
        type: "tool_result",
        tool_use_id: block.id,
        content: JSON.stringify(result),
      });
    }

    messages.push({ role: "user", content: toolResults });
  }
}

// ─── CLI entry point ─────────────────────────────────────────────────────────

const task = process.argv.slice(2).join(" ") ||
  "List any media files in the current directory and describe what video editing tools are available.";

runVideoEditor(task).catch((err) => {
  console.error("Error:", err);
  process.exit(1);
});
