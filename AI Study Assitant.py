import pygame
import sys
import os
import json
import time
import re
import PyPDF2  # Add this for PDF support

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False
    print("Groq package not installed. Run: pip install groq")

# Your actual API key
GROQ_API_KEY = "USE Your API"

# Initialize Groq client
if GROQ_AVAILABLE and GROQ_API_KEY:
    try:
        groq_client = Groq(api_key=GROQ_API_KEY)
        print("Groq API initialized successfully!")
    except Exception as e:
        groq_client = None
        print(f"Failed to initialize Groq: {e}")
else:
    groq_client = None
    print("Groq API not configured properly")

def read_pdf(file_path):
    """Read PDF file and extract text"""
    try:
        import PyPDF2
        text = []
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text.append(page_text)
        return '\n'.join(text)
    except ImportError:
        print("PyPDF2 not installed. Run: pip install PyPDF2")
        return None
    except Exception as e:
        print(f"Error reading PDF: {e}")
        return None

def read_docx(file_path):
    """Read DOCX file"""
    try:
        from docx import Document
        doc = Document(file_path)
        text = []
        for para in doc.paragraphs:
            if para.text.strip():
                text.append(para.text.strip())
        return '\n'.join(text)
    except ImportError:
        print("python-docx not installed. Run: pip install python-docx")
        return None
    except Exception as e:
        print(f"Error reading DOCX: {e}")
        return None

def read_file(file_path):
    """Read any file - with proper handling for different formats"""
    try:
        ext = os.path.splitext(file_path)[1].lower()
        
        # Handle different file types
        if ext == '.pdf':
            return read_pdf(file_path)
        elif ext == '.docx':
            return read_docx(file_path)
        else:
            # For text files, read with error handling
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
    except Exception as e:
        print(f"Error reading file: {e}")
        return None

def clean_text_for_display(text):
    """Clean text to remove any characters that might cause pygame rendering issues"""
    # Remove null characters and other problematic control characters
    cleaned = ''.join(char for char in text if ord(char) >= 32 or char in '\n\r\t')
    # Limit length to prevent performance issues
    if len(cleaned) > 5000:
        cleaned = cleaned[:5000] + "... (content truncated for display)"
    return cleaned

def generate_with_groq(prompt, system_msg, max_tokens=1500, response_format=None):
    """Generate content using Groq API"""
    try:
        if not groq_client:
            return "Error: Groq API not initialized. Please check your API key."
        
        # Updated models - removed deprecated ones
        models_to_try = [
            "llama-3.1-8b-instant",
            "llama3-70b-8192",
            "gemma2-9b-it",
            "llama-3.2-3b-preview"
        ]
        
        for model in models_to_try:
            try:
                print(f"Trying model: {model}")
                
                # Prepare messages
                messages = [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": prompt}
                ]
                
                # Add JSON instruction for structured outputs
                if response_format == "json":
                    messages[0]["content"] += " You must respond with valid JSON only."
                
                response = groq_client.chat.completions.create(
                    model=model,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=0.7
                )
                
                content = response.choices[0].message.content
                print(f"Success with model: {model}")
                
                # For JSON responses, ensure we return clean JSON
                if response_format == "json":
                    # Try to extract JSON if it's wrapped in markdown
                    content = extract_json_from_response(content)
                
                return content
                
            except Exception as model_error:
                print(f"Model {model} failed: {str(model_error)[:100]}...")
                continue
        
        return "Error: All Groq models failed. Please try again later."
        
    except Exception as e:
        return f"Error: {str(e)}"

def extract_json_from_response(content):
    """Extract JSON from response that might contain markdown or extra text"""
    try:
        # Try to parse as-is first
        json.loads(content)
        return content
    except:
        pass
    
    # Try to extract from markdown code blocks
    json_pattern = r'```(?:json)?\s*([\s\S]*?)\s*```'
    matches = re.findall(json_pattern, content)
    
    for match in matches:
        try:
            json.loads(match.strip())
            return match.strip()
        except:
            continue
    
    # Try to find anything that looks like JSON array
    array_pattern = r'\[\s*\{.*\}\s*\]'
    matches = re.findall(array_pattern, content, re.DOTALL)
    
    for match in matches:
        try:
            json.loads(match)
            return match
        except:
            continue
    
    # If all else fails, return the original
    return content

def generate_notes_with_groq(text):
    """Generate study notes using Groq"""
    print("Generating notes with Groq AI...")
    
    # Clean the text before sending to API
    clean_text = text[:4000].replace('\x00', '')  # Remove null characters
    
    prompt = f"""Analyze this educational content and create organized study notes.

Content:
{clean_text}

Create comprehensive study notes with:
1. Main Topics (as headers with ##)
2. Key Definitions
3. Important Concepts
4. Examples
5. Formulas/Algorithms (if any)

Format with clear headers and bullet points. Make it study-friendly."""

    system_msg = "You are an expert study assistant who creates excellent, well-organized study notes."
    
    notes = generate_with_groq(prompt, system_msg, max_tokens=2000)
    
    if not notes.startswith("Error"):
        print(f"Generated {len(notes)} characters of notes")
    
    return notes

def generate_quiz_with_groq(text):
    """Generate quiz questions using Groq"""
    print("Generating quiz with Groq AI...")
    
    # Clean the text before sending to API
    clean_text = text[:3000].replace('\x00', '')
    
    prompt = f"""Create exactly 10 multiple-choice quiz questions from this content.

Content:
{clean_text}

Return ONLY a JSON array in this EXACT format:
[
  {{
    "question": "Clear question text",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "correct": 0,
    "explanation": "Why this is correct"
  }}
]

Requirements:
- Exactly 10 questions
- Mix of definitions, concepts, and applications
- Clear, educational questions
- ONLY return valid JSON, nothing else"""

    system_msg = "You are a quiz generator. Return ONLY valid JSON array. No explanations, no markdown, just pure JSON."
    
    result = generate_with_groq(prompt, system_msg, max_tokens=2000, response_format="json")
    
    try:
        # Try to parse the result
        questions = json.loads(result)
        
        # Validate structure
        if isinstance(questions, list) and len(questions) > 0:
            # Ensure we have exactly 10 questions
            questions = questions[:10]
            while len(questions) < 10:
                questions.append({
                    "question": f"Question {len(questions) + 1} about the topic",
                    "options": ["Option A", "Option B", "Option C", "Option D"],
                    "correct": 0,
                    "explanation": "Review the material"
                })
            
            print(f"Generated {len(questions)} quiz questions")
            return questions
        else:
            raise ValueError("Invalid JSON structure")
        
    except Exception as e:
        print(f"JSON parsing error: {e}")
        print(f"Raw response: {result[:200]}...")
        
        # Return fallback questions based on the actual content
        return create_fallback_quiz(clean_text)

def create_fallback_quiz(text):
    """Create fallback quiz questions based on content"""
    # Extract sentences that might be questions
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 20][:10]
    
    questions = []
    for i in range(10):
        if i < len(sentences):
            sentence = sentences[i]
            # Truncate long sentences for question
            question_text = sentence[:80] + "..." if len(sentence) > 80 else sentence
            questions.append({
                "question": f"Based on the material: {question_text}",
                "options": [
                    "This statement is correct",
                    "This statement is incorrect",
                    "Partially correct",
                    "None of the above"
                ],
                "correct": 0,
                "explanation": f"This concept is explained in the study material: {sentence[:100]}"
            })
        else:
            questions.append({
                "question": f"Question {i+1}: What is a key concept from the material?",
                "options": ["Concept A", "Concept B", "Concept C", "Concept D"],
                "correct": 0,
                "explanation": "Review the material to understand this concept better."
            })
    
    print(f"Created {len(questions)} fallback quiz questions")
    return questions

def generate_flashcards_with_groq(text):
    """Generate flashcards using Groq"""
    print("Generating flashcards with Groq AI...")
    
    # Clean the text before sending to API
    clean_text = text[:3000].replace('\x00', '')
    
    prompt = f"""Create exactly 10 flashcards from this educational content.

Content:
{clean_text}

Return ONLY a JSON array in this EXACT format:
[
  {{
    "front": "Question or term",
    "back": "Answer or definition",
    "category": "Topic name"
  }}
]

Focus on:
- Key definitions and terms
- Important concepts
- Formulas or algorithms
- Practical examples

Return ONLY valid JSON, nothing else."""

    system_msg = "You are a flashcard generator. Return ONLY valid JSON array. No explanations, no markdown, just pure JSON."
    
    result = generate_with_groq(prompt, system_msg, max_tokens=1500, response_format="json")
    
    try:
        flashcards = json.loads(result)
        
        if isinstance(flashcards, list) and len(flashcards) > 0:
            flashcards = flashcards[:10]
            while len(flashcards) < 10:
                flashcards.append({
                    "front": f"Key Point {len(flashcards) + 1}",
                    "back": "Important concept from your study material",
                    "category": "General"
                })
            
            print(f"Generated {len(flashcards)} flashcards")
            return flashcards
        else:
            raise ValueError("Invalid JSON structure")
        
    except Exception as e:
        print(f"JSON parsing error: {e}")
        print(f"Raw response: {result[:200]}...")
        
        # Create fallback flashcards from content
        return create_fallback_flashcards(clean_text)

def create_fallback_flashcards(text):
    """Create fallback flashcards based on content"""
    # Extract sentences as potential flashcards
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 20][:15]
    
    flashcards = []
    for i in range(10):
        if i < len(sentences):
            sentence = sentences[i]
            # Split long sentences
            if len(sentence) > 100:
                front = sentence[:50] + "..."
                back = sentence
            else:
                front = f"Concept {i+1}"
                back = sentence
        else:
            front = f"Flashcard {i+1}"
            back = "Key concept from study material"
        
        flashcards.append({
            "front": front,
            "back": back,
            "category": "General"
        })
    
    print(f"Created {len(flashcards)} fallback flashcards")
    return flashcards

def export_to_docx(notes, filename):
    """Export notes to DOCX"""
    try:
        from docx import Document
        from docx.shared import Pt
        
        doc = Document()
        
        title = doc.add_heading('AI Study Assistant - Notes', 0)
        doc.add_paragraph(f"Generated: {time.strftime('%B %d, %Y at %H:%M')}")
        doc.add_paragraph("_" * 50)
        
        lines = notes.split('\n')
        for line in lines:
            if line.strip():
                if line.startswith('##') or line.startswith('#'):
                    doc.add_heading(line.replace('#', '').strip(), level=2)
                elif line.startswith('**') and line.endswith('**'):
                    doc.add_heading(line.replace('**', '').strip(), level=3)
                else:
                    # Clean any remaining null characters
                    clean_line = line.replace('\x00', '')
                    doc.add_paragraph(clean_line)
        
        doc.save(filename)
        print(f"DOCX exported: {filename}")
        return True
    except ImportError:
        print(f"python-docx not installed. Run: pip install python-docx")
        return False
    except Exception as e:
        print(f"DOCX export error: {e}")
        return False

def export_to_pdf(notes, filename):
    """Export notes to PDF"""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        
        doc = SimpleDocTemplate(filename, pagesize=letter)
        styles = getSampleStyleSheet()
        story = []
        
        story.append(Paragraph("AI Study Assistant - Notes", styles['Title']))
        story.append(Paragraph(f"Generated: {time.strftime('%B %d, %Y')}", styles['Normal']))
        story.append(Spacer(1, 0.3*inch))
        
        lines = notes.split('\n')
        for line in lines:
            if line.strip():
                # Clean any remaining null characters
                clean_line = line.replace('\x00', '')
                if clean_line.startswith('##') or clean_line.startswith('#'):
                    story.append(Spacer(1, 0.2*inch))
                    story.append(Paragraph(clean_line.replace('#', '').strip(), styles['Heading2']))
                else:
                    story.append(Paragraph(clean_line, styles['BodyText']))
                    story.append(Spacer(1, 0.1*inch))
        
        doc.build(story)
        print(f"PDF exported: {filename}")
        return True
    except ImportError:
        print(f"ReportLab not installed. Run: pip install reportlab")
        return False
    except Exception as e:
        print(f"PDF export error: {e}")
        return False

SCREEN_WIDTH = 1100
SCREEN_HEIGHT = 750
FPS = 60

BG_COLOR = (245, 247, 250)
PRIMARY_COLOR = (52, 152, 219)
SECONDARY_COLOR = (46, 204, 113)
ACCENT_COLOR = (155, 89, 182)
DANGER_COLOR = (231, 76, 60)
SUCCESS_COLOR = (39, 174, 96)
WHITE = (255, 255, 255)
BLACK = (30, 30, 30)
GRAY = (149, 165, 166)
LIGHT_GRAY = (236, 240, 241)

class Button:
    def __init__(self, x, y, w, h, text, color=PRIMARY_COLOR):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.color = color
        self.font = pygame.font.Font(None, 26)
        self.hover = False
    
    def draw(self, screen):
        color = tuple(min(c + 20, 255) for c in self.color) if self.hover else self.color
        pygame.draw.rect(screen, color, self.rect, border_radius=12)
        pygame.draw.rect(screen, WHITE, self.rect, 2, border_radius=12)
        
        text_surf = self.font.render(self.text, True, WHITE)
        text_rect = text_surf.get_rect(center=self.rect.center)
        screen.blit(text_surf, text_rect)
    
    def is_clicked(self, pos):
        return self.rect.collidepoint(pos)
    
    def update_hover(self, pos):
        self.hover = self.rect.collidepoint(pos)

class TabButton:
    def __init__(self, x, y, w, h, text):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.active = False
        self.font = pygame.font.Font(None, 24)
    
    def draw(self, screen):
        color = PRIMARY_COLOR if self.active else LIGHT_GRAY
        text_color = WHITE if self.active else BLACK
        
        pygame.draw.rect(screen, color, self.rect, border_radius=8)
        
        text_surf = self.font.render(self.text, True, text_color)
        text_rect = text_surf.get_rect(center=self.rect.center)
        screen.blit(text_surf, text_rect)
    
    def is_clicked(self, pos):
        return self.rect.collidepoint(pos)

class AIStudyAssistant:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("AI Study Assistant - Groq Powered")
        self.clock = pygame.time.Clock()
        
        self.title_font = pygame.font.Font(None, 52)
        self.heading_font = pygame.font.Font(None, 36)
        self.body_font = pygame.font.Font(None, 24)
        self.small_font = pygame.font.Font(None, 20)
        
        self.current_view = 'home'
        self.selected_file = None
        self.file_text = None
        self.results = None
        self.current_question = 0
        self.current_flashcard = 0
        self.flashcard_flipped = False
        self.selected_answer = None
        self.show_explanation = False
        self.scroll_offset = 0
        self.processing = False
        
        self.create_ui()
        print("="*60)
        print("AI POWERED STUDY ASSISTANT")
        print("="*60)
    
    def create_ui(self):
        self.home_buttons = [
            Button(400, 250, 300, 70, "UPLOAD FILE", SECONDARY_COLOR),
            Button(400, 350, 300, 70, "ANALYZE NOW", PRIMARY_COLOR)
        ]
        
        tab_width = 200
        self.tabs = [
            TabButton(50, 20, tab_width, 50, "Home"),
            TabButton(260, 20, tab_width, 50, "Notes"),
            TabButton(470, 20, tab_width, 50, "Quiz"),
            TabButton(680, 20, tab_width, 50, "Flashcards")
        ]
        self.tabs[0].active = True
        
        self.nav_prev = Button(100, 650, 150, 50, "Previous", GRAY)
        self.nav_next = Button(850, 650, 150, 50, "Next", PRIMARY_COLOR)
        
        self.export_pdf_btn = Button(700, 650, 150, 50, "Export PDF", DANGER_COLOR)
        self.export_docx_btn = Button(870, 650, 150, 50, "Export DOCX", PRIMARY_COLOR)
    
    def open_file_dialog(self):
        try:
            import tkinter as tk
            from tkinter import filedialog
            
            root = tk.Tk()
            root.withdraw()
            root.attributes('-topmost', True)
            
            file_path = filedialog.askopenfilename(
                title="Select Study Material",
                filetypes=[
                    ("PDF files", "*.pdf"),
                    ("Word files", "*.docx"),
                    ("Text files", "*.txt"),
                    ("All files", "*.*")
                ]
            )
            
            root.destroy()
            return file_path if file_path else None
        except Exception as e:
            print(f"File dialog error: {e}")
            return None
    
    def analyze_file(self):
        if not self.selected_file:
            print("No file selected!")
            return False
        
        if not groq_client:
            print("Groq API not configured! Please check your API key.")
            return False
        
        print(f"Reading: {os.path.basename(self.selected_file)}")
        
        text = read_file(self.selected_file)
        if not text or len(text) < 50:
            print("File is empty or too short")
            return False
        
        self.file_text = text
        print(f"Read {len(text)} characters")
        
        self.processing = True
        self.current_view = 'processing'
        
        # Generate all content
        notes = generate_notes_with_groq(text)
        quiz = generate_quiz_with_groq(text)
        flashcards = generate_flashcards_with_groq(text)
        
        self.results = {
            'notes': notes,
            'quiz': quiz,
            'flashcards': flashcards,
            'filename': os.path.basename(self.selected_file),
            'timestamp': time.strftime("%H:%M:%S")
        }
        
        print(f"Analysis complete!")
        
        self.processing = False
        return True
    
    def draw_home_view(self):
        title = self.title_font.render("AI STUDY ASSISTANT", True, PRIMARY_COLOR)
        subtitle = self.body_font.render("Powered by Groq AI • 100% FREE • Super Fast", True, SUCCESS_COLOR)
        
        self.screen.blit(title, (SCREEN_WIDTH//2 - title.get_width()//2, 120))
        self.screen.blit(subtitle, (SCREEN_WIDTH//2 - subtitle.get_width()//2, 180))
        
        if self.selected_file:
            info_rect = pygame.Rect(300, 450, 500, 100)
            pygame.draw.rect(self.screen, WHITE, info_rect, border_radius=15)
            pygame.draw.rect(self.screen, SECONDARY_COLOR, info_rect, 3, border_radius=15)
            
            filename = os.path.basename(self.selected_file)
            file_text = self.body_font.render(f"Selected: {filename}", True, SECONDARY_COLOR)
            self.screen.blit(file_text, (320, 470))
            
            if self.results:
                stats = f"Ready: Notes • Quiz (10) • Flashcards (10)"
                stats_text = self.small_font.render(stats, True, SUCCESS_COLOR)
                self.screen.blit(stats_text, (320, 510))
        else:
            instructions = [
                "1. Click UPLOAD FILE to select your study material",
                "2. Click ANALYZE NOW to generate AI-powered content",
                "3. Explore Notes, Quiz, and Flashcards tabs",
                "",
                "All content is generated by Groq AI for FREE!"
            ]
            
            y = 450
            for line in instructions:
                text = self.small_font.render(line, True, BLACK)
                self.screen.blit(text, (SCREEN_WIDTH//2 - 240, y))
                y += 30
        
        for btn in self.home_buttons:
            btn.update_hover(pygame.mouse.get_pos())
            btn.draw(self.screen)
    
    def draw_notes_view(self):
        if not self.results:
            self.draw_no_data()
            return
        
        title = self.heading_font.render("STUDY NOTES", True, PRIMARY_COLOR)
        self.screen.blit(title, (50, 90))
        
        info = f"File: {self.results['filename']}"
        info_text = self.small_font.render(info, True, GRAY)
        self.screen.blit(info_text, (50, 140))
        
        notes_rect = pygame.Rect(50, 180, 1000, 450)
        pygame.draw.rect(self.screen, WHITE, notes_rect, border_radius=10)
        pygame.draw.rect(self.screen, LIGHT_GRAY, notes_rect, 2, border_radius=10)
        
        notes = self.results['notes']
        # Clean notes for display
        notes = clean_text_for_display(notes)
        lines = notes.split('\n')
        
        y = 200 - self.scroll_offset
        for line in lines:
            if y > 165 and y < 620:
                line = line.strip()
                if not line:
                    y += 15
                    continue
                
                # Clean line for pygame rendering
                clean_line = line.replace('\x00', '')
                
                if clean_line.startswith('##') or clean_line.startswith('#') or (len(clean_line) < 60 and clean_line.isupper()):
                    text = self.body_font.render(clean_line.replace('#', '').strip(), True, PRIMARY_COLOR)
                    self.screen.blit(text, (70, y))
                    y += 35
                else:
                    words = clean_line.split()
                    current_line = []
                    for word in words:
                        test = ' '.join(current_line + [word])
                        if len(test) < 90:
                            current_line.append(word)
                        else:
                            if current_line:
                                text = self.small_font.render(' '.join(current_line), True, BLACK)
                                self.screen.blit(text, (70, y))
                                y += 25
                            current_line = [word]
                    
                    if current_line:
                        text = self.small_font.render(' '.join(current_line), True, BLACK)
                        self.screen.blit(text, (70, y))
                        y += 25
            else:
                y += 25
        
        self.export_pdf_btn.update_hover(pygame.mouse.get_pos())
        self.export_docx_btn.update_hover(pygame.mouse.get_pos())
        self.export_pdf_btn.draw(self.screen)
        self.export_docx_btn.draw(self.screen)
        
        hint = self.small_font.render("Use mouse wheel to scroll", True, GRAY)
        self.screen.blit(hint, (50, 660))
    
    def draw_quiz_view(self):
        if not self.results or not self.results['quiz']:
            self.draw_no_data()
            return
        
        quiz = self.results['quiz']
        q = quiz[self.current_question]
        
        title = self.heading_font.render("QUIZ MODE", True, ACCENT_COLOR)
        self.screen.blit(title, (50, 90))
        
        progress = f"Question {self.current_question + 1} of {len(quiz)}"
        progress_text = self.body_font.render(progress, True, GRAY)
        self.screen.blit(progress_text, (SCREEN_WIDTH - 250, 95))
        
        card = pygame.Rect(100, 180, 900, 450)
        pygame.draw.rect(self.screen, WHITE, card, border_radius=15)
        pygame.draw.rect(self.screen, ACCENT_COLOR, card, 3, border_radius=15)
        
        badge = pygame.Rect(120, 200, 60, 40)
        pygame.draw.rect(self.screen, ACCENT_COLOR, badge, border_radius=8)
        badge_text = self.body_font.render(f"Q{self.current_question + 1}", True, WHITE)
        self.screen.blit(badge_text, (135, 208))
        
        question = q['question']
        # Clean question for display
        question = question.replace('\x00', '')
        words = question.split()
        lines = []
        current = []
        for word in words:
            if len(' '.join(current + [word])) < 60:
                current.append(word)
            else:
                lines.append(' '.join(current))
                current = [word]
        if current:
            lines.append(' '.join(current))
        
        y = 260
        for line in lines[:3]:
            text = self.body_font.render(line, True, BLACK)
            self.screen.blit(text, (130, y))
            y += 35
        
        y = 370
        for i, option in enumerate(q['options']):
            option_rect = pygame.Rect(130, y, 820, 50)
            
            if self.show_explanation:
                if i == q['correct']:
                    color = SUCCESS_COLOR
                elif i == self.selected_answer:
                    color = DANGER_COLOR
                else:
                    color = LIGHT_GRAY
            elif self.selected_answer == i:
                color = PRIMARY_COLOR
            else:
                color = LIGHT_GRAY
            
            pygame.draw.rect(self.screen, color, option_rect, border_radius=8)
            
            letter_rect = pygame.Rect(140, y + 12, 30, 26)
            letter_color = WHITE if (self.selected_answer == i or (self.show_explanation and i == q['correct'])) else ACCENT_COLOR
            bg_color = ACCENT_COLOR if (self.selected_answer != i and not (self.show_explanation and i == q['correct'])) else color
            pygame.draw.rect(self.screen, bg_color, letter_rect, border_radius=5)
            letter = self.small_font.render(chr(65 + i), True, letter_color if self.selected_answer != i else WHITE)
            self.screen.blit(letter, (148, y + 14))
            
            # Clean option text
            clean_option = str(option).replace('\x00', '')[:70]
            opt_text = self.small_font.render(clean_option, True, WHITE if (self.show_explanation and (i == q['correct'] or i == self.selected_answer)) or self.selected_answer == i else BLACK)
            self.screen.blit(opt_text, (185, y + 16))
            
            y += 60
        
        if self.show_explanation and 'explanation' in q:
            exp_rect = pygame.Rect(130, 580, 820, 40)
            pygame.draw.rect(self.screen, (255, 243, 205), exp_rect, border_radius=8)
            # Clean explanation
            clean_explanation = q['explanation'].replace('\x00', '')[:80]
            exp_text = self.small_font.render(f"Explanation: {clean_explanation}", True, BLACK)
            self.screen.blit(exp_text, (145, 593))
        
        self.nav_prev.update_hover(pygame.mouse.get_pos())
        self.nav_next.update_hover(pygame.mouse.get_pos())
        self.nav_prev.draw(self.screen)
        self.nav_next.draw(self.screen)
    
    def draw_flashcards_view(self):
        if not self.results or not self.results['flashcards']:
            self.draw_no_data()
            return
        
        cards = self.results['flashcards']
        card = cards[self.current_flashcard]
        
        title = self.heading_font.render("FLASHCARDS", True, SECONDARY_COLOR)
        self.screen.blit(title, (50, 90))
        
        progress = f"Card {self.current_flashcard + 1} of {len(cards)}"
        progress_text = self.body_font.render(progress, True, GRAY)
        self.screen.blit(progress_text, (SCREEN_WIDTH - 230, 95))
        
        card_rect = pygame.Rect(200, 200, 700, 350)
        
        shadow = card_rect.copy()
        shadow.x += 5
        shadow.y += 5
        pygame.draw.rect(self.screen, LIGHT_GRAY, shadow, border_radius=20)
        
        color = SECONDARY_COLOR if not self.flashcard_flipped else PRIMARY_COLOR
        pygame.draw.rect(self.screen, color, card_rect, border_radius=20)
        
        content = card['front'] if not self.flashcard_flipped else card['back']
        # Clean content for display
        content = content.replace('\x00', '')
        
        words = content.split()
        lines = []
        current = []
        for word in words:
            if len(' '.join(current + [word])) < 40:
                current.append(word)
            else:
                lines.append(' '.join(current))
                current = [word]
        if current:
            lines.append(' '.join(current))
        
        total_h = len(lines) * 40
        y = card_rect.centery - total_h // 2
        
        for line in lines[:6]:
            text = self.body_font.render(line, True, WHITE)
            self.screen.blit(text, (card_rect.centerx - text.get_width()//2, y))
            y += 40
        
        side = "FRONT" if not self.flashcard_flipped else "BACK"
        side_rect = pygame.Rect(card_rect.right - 100, card_rect.top + 20, 80, 30)
        pygame.draw.rect(self.screen, WHITE, side_rect, border_radius=8)
        side_text = self.small_font.render(side, True, color)
        self.screen.blit(side_text, (side_rect.x + 15, side_rect.y + 8))
        
        cat = card.get('category', 'General')
        cat_rect = pygame.Rect(card_rect.left + 20, card_rect.top + 20, 100, 30)
        pygame.draw.rect(self.screen, WHITE, cat_rect, border_radius=8)
        cat_text = self.small_font.render(cat, True, color)
        self.screen.blit(cat_text, (cat_rect.x + 10, cat_rect.y + 8))
        
        flip_text = self.small_font.render("Click card to flip", True, GRAY)
        self.screen.blit(flip_text, (SCREEN_WIDTH//2 - flip_text.get_width()//2, 570))
        
        self.nav_prev.update_hover(pygame.mouse.get_pos())
        self.nav_next.update_hover(pygame.mouse.get_pos())
        self.nav_prev.draw(self.screen)
        self.nav_next.draw(self.screen)
        
        return card_rect
    
    def draw_processing_view(self):
        title = self.title_font.render("PROCESSING...", True, PRIMARY_COLOR)
        self.screen.blit(title, (SCREEN_WIDTH//2 - title.get_width()//2, 200))
        
        dots = "." * ((pygame.time.get_ticks() // 500) % 4)
        status = f"Generating with Groq AI{dots}"
        status_text = self.body_font.render(status, True, GRAY)
        self.screen.blit(status_text, (SCREEN_WIDTH//2 - status_text.get_width()//2, 280))
        
        steps = [
            "Reading your file...",
            "Generating study notes...",
            "Creating quiz questions...",
            "Building flashcards..."
        ]
        
        y = 350
        current_step = (pygame.time.get_ticks() // 1000) % len(steps)
        for i, step in enumerate(steps):
            color = SUCCESS_COLOR if i < current_step else GRAY if i == current_step else LIGHT_GRAY
            text = self.small_font.render(step, True, color)
            self.screen.blit(text, (SCREEN_WIDTH//2 - text.get_width()//2, y))
            y += 40
        
        hint = self.small_font.render("Groq is FAST! Usually takes 5-10 seconds...", True, SUCCESS_COLOR)
        self.screen.blit(hint, (SCREEN_WIDTH//2 - hint.get_width()//2, 550))
    
    def draw_no_data(self):
        text = self.heading_font.render("No data available", True, GRAY)
        self.screen.blit(text, (SCREEN_WIDTH//2 - text.get_width()//2, SCREEN_HEIGHT//2 - 50))
        
        hint = self.body_font.render("Go to Home and analyze a file first", True, GRAY)
        self.screen.blit(hint, (SCREEN_WIDTH//2 - hint.get_width()//2, SCREEN_HEIGHT//2 + 10))
    
    def handle_quiz_click(self, pos):
        if not self.results or self.show_explanation:
            return
        
        q = self.results['quiz'][self.current_question]
        y = 370
        for i in range(len(q['options'])):
            option_rect = pygame.Rect(130, y, 820, 50)
            if option_rect.collidepoint(pos):
                self.selected_answer = i
                self.show_explanation = True
                print(f"Selected: {chr(65 + i)}, Correct: {chr(65 + q['correct'])}")
                return
            y += 60
    
    def export_notes(self, format_type):
        if not self.results:
            return
        
        filename = f"study_notes_{int(time.time())}.{format_type}"
        notes = self.results['notes']
        
        if format_type == 'pdf':
            success = export_to_pdf(notes, filename)
        elif format_type == 'docx':
            success = export_to_docx(notes, filename)
        else:
            success = False
        
        if success:
            print(f"Exported to {filename}")
            self.show_export_confirmation(filename)
    
    def show_export_confirmation(self, filename):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        overlay.set_alpha(200)
        overlay.fill(BLACK)
        self.screen.blit(overlay, (0, 0))
        
        msg = self.heading_font.render(f"Exported!", True, SUCCESS_COLOR)
        self.screen.blit(msg, (SCREEN_WIDTH//2 - msg.get_width()//2, SCREEN_HEIGHT//2 - 50))
        
        file_text = self.body_font.render(filename, True, WHITE)
        self.screen.blit(file_text, (SCREEN_WIDTH//2 - file_text.get_width()//2, SCREEN_HEIGHT//2 + 10))
        
        pygame.display.flip()
        pygame.time.wait(2000)
    
    def run(self):
        running = True
        card_rect = None
        
        while running:
            mouse_pos = pygame.mouse.get_pos()
            
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                
                if event.type == pygame.MOUSEWHEEL and self.current_view == 'notes':
                    self.scroll_offset -= event.y * 30
                    self.scroll_offset = max(0, self.scroll_offset)
                
                if event.type == pygame.MOUSEBUTTONDOWN:
                    for i, tab in enumerate(self.tabs):
                        if tab.is_clicked(mouse_pos):
                            if self.processing:
                                continue
                            
                            for t in self.tabs:
                                t.active = False
                            tab.active = True
                            
                            views = ['home', 'notes', 'quiz', 'flashcards']
                            self.current_view = views[i]
                            self.scroll_offset = 0
                            print(f"Switched to {self.current_view}")
                    
                    if self.current_view == 'home':
                        for btn in self.home_buttons:
                            if btn.is_clicked(mouse_pos):
                                if "UPLOAD" in btn.text:
                                    file = self.open_file_dialog()
                                    if file:
                                        self.selected_file = file
                                        print(f"Selected: {os.path.basename(file)}")
                                
                                elif "ANALYZE" in btn.text:
                                    if self.selected_file:
                                        success = self.analyze_file()
                                        if success:
                                            self.current_view = 'notes'
                                            self.tabs[0].active = False
                                            self.tabs[1].active = True
                                    else:
                                        print("Please select a file first!")
                    
                    elif self.current_view == 'notes':
                        if self.export_pdf_btn.is_clicked(mouse_pos):
                            self.export_notes('pdf')
                        elif self.export_docx_btn.is_clicked(mouse_pos):
                            self.export_notes('docx')
                    
                    elif self.current_view == 'quiz':
                        self.handle_quiz_click(mouse_pos)
                        
                        if self.nav_prev.is_clicked(mouse_pos):
                            if self.current_question > 0:
                                self.current_question -= 1
                                self.selected_answer = None
                                self.show_explanation = False
                        
                        elif self.nav_next.is_clicked(mouse_pos):
                            if self.results and self.current_question < len(self.results['quiz']) - 1:
                                self.current_question += 1
                                self.selected_answer = None
                                self.show_explanation = False
                    
                    elif self.current_view == 'flashcards':
                        if card_rect and card_rect.collidepoint(mouse_pos):
                            self.flashcard_flipped = not self.flashcard_flipped
                        
                        if self.nav_prev.is_clicked(mouse_pos):
                            if self.current_flashcard > 0:
                                self.current_flashcard -= 1
                                self.flashcard_flipped = False
                        
                        elif self.nav_next.is_clicked(mouse_pos):
                            if self.results and self.current_flashcard < len(self.results['flashcards']) - 1:
                                self.current_flashcard += 1
                                self.flashcard_flipped = False
            
            self.screen.fill(BG_COLOR)
            
            if not self.processing:
                for tab in self.tabs:
                    tab.draw(self.screen)
            
            if self.current_view == 'home':
                self.draw_home_view()
            elif self.current_view == 'processing':
                self.draw_processing_view()
            elif self.current_view == 'notes':
                self.draw_notes_view()
            elif self.current_view == 'quiz':
                self.draw_quiz_view()
            elif self.current_view == 'flashcards':
                card_rect = self.draw_flashcards_view()
            
            pygame.display.flip()
            self.clock.tick(FPS)
        
        pygame.quit()
        sys.exit()

if __name__ == "__main__":
    print("="*80)
    print("AI STUDY ASSISTANT - GROQ POWERED (100% FREE!)")
    print("="*80)
    print("\nRequired Packages:")
    print("   pip install groq pygame python-docx reportlab PyPDF2")
    print("\nFeatures:")
    print("   Real AI-generated content with Groq")
    print("   100% FREE - No credit card needed")
    print("   10 quiz questions with answers")
    print("   10 interactive flashcards")
    print("   Export notes to PDF/DOCX")
    print("   PDF file support added!")
    print("\nAPI Status: ", end="")
    
    if GROQ_AVAILABLE and groq_client:
        print("Configured and ready!")
    else:
        print("Not configured properly")
    
    print("="*80 + "\n")
    
    try:
        app = AIStudyAssistant()
        app.run()
    except KeyboardInterrupt:
        print("\n\nGoodbye!")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()