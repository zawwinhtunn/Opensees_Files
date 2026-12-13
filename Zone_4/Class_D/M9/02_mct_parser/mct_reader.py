import os
import glob


class MCTReader:
    """Reads MIDAS Civil .mct file(s) and splits lines by *COMMAND headers."""

    def __init__(self, mct_path):
        self.mct_path = mct_path
        self.sections = self._read_and_split()

    def _read_and_split(self):
        lines = []
        if os.path.exists(self.mct_path):
            file_list = [self.mct_path]
        else:
            base, ext = os.path.splitext(self.mct_path)
            file_list = sorted(glob.glob(f"{base}-*{ext}"))
            if not file_list:
                raise FileNotFoundError(f"MCT file not found: {self.mct_path}")

        for fp in file_list:
            with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                lines.extend(f.readlines())

        sections = {}
        current_cmd = None
        for line in lines:
            s = line.strip()
            if not s or s.startswith(";"):
                continue
            if s.startswith("*"):
                head = s.split(";")[0].strip().upper()
                if head.startswith("*USE-STLD"):
                    sub = head.split(",")[1].strip()
                    current_cmd = f"*USE-STLD:{sub}"
                else:
                    current_cmd = head
                sections.setdefault(current_cmd, [])
            elif current_cmd is not None:
                sections[current_cmd].append(s)
        return sections

    def get(self, command_name):
        return self.sections.get(command_name.upper(), [])

    @staticmethod
    def expand_list(list_str):
        """Expands MIDAS shorthand lists such as '63to99by9' or '1to10'."""
        items = []
        for tok in list_str.replace(",", " ").split():
            low = tok.lower()
            if "to" in low:
                parts = low.split("to")
                start = int(parts[0])
                if "by" in parts[1]:
                    end_s, step_s = parts[1].split("by")
                    end, step = int(end_s), int(step_s)
                else:
                    end, step = int(parts[1]), 1
                items.extend(range(start, end + 1, step))
            elif tok.isdigit():
                items.append(int(tok))
        return items
