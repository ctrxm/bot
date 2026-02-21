#!/usr/bin/env python3
"""
The Nano Button - Playwright Auto Click Script
==============================================
Script menggunakan Playwright untuk otomatisasi browser.
Lebih cepat dan stabil dibanding Selenium.

REQUIREMENTS:
- pip install playwright
- playwright install chromium

FITUR:
- Auto-handle Turnstile captcha
- Auto-solve Proof-of-Work challenge
- Intercept API requests/responses
- Headless mode support
"""

import asyncio
import json
import base64
import hashlib
import time
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Try to import playwright
try:
    from playwright.async_api import async_playwright, Page, Route
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    logger.error("Playwright not installed. Run: pip install playwright && playwright install chromium")
    PLAYWRIGHT_AVAILABLE = False


class NanoButtonPlaywrightBot:
    """Bot menggunakan Playwright"""
    
    def __init__(self, headless=False):
        if not PLAYWRIGHT_AVAILABLE:
            raise ImportError("Playwright not installed!")
        
        self.headless = headless
        self.browser = None
        self.context = None
        self.page = None
        self.stats = {
            'clicks': 0,
            'success': 0,
            'failed': 0,
            'earned': 0.0
        }
        self.api_data = {}
    
    async def init_browser(self):
        """Initialize browser dengan anti-detection"""
        logger.info("Initializing Playwright browser...")
        
        self.playwright = await async_playwright().start()
        
        # Launch browser dengan anti-detection
        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-web-security',
                '--disable-features=IsolateOrigins,site-per-process',
            ]
        )
        
        # Create context dengan user agent dan viewport
        self.context = await self.browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            viewport={'width': 1920, 'height': 1080},
            locale='en-US',
            timezone_id='America/New_York',
        )
        
        # Add init script untuk anti-detection
        await self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });
            window.chrome = { runtime: {} };
        """)
        
        # Create page
        self.page = await self.context.new_page()
        
        # Intercept API requests
        await self.page.route('**/api/**', self.handle_api_route)
        
        logger.info("✓ Browser initialized!")
    
    async def handle_api_route(self, route: Route):
        """Handle API requests untuk logging"""
        request = route.request
        url = request.url
        
        if '/api/session' in url:
            logger.debug(f"API Request: {url}")
        elif '/api/c' in url:
            logger.debug(f"API Request: {url}")
        elif '/api/captcha' in url:
            logger.debug(f"API Request: {url}")
        
        await route.continue_()
    
    async def solve_pow(self, challenge_data: dict) -> dict:
        """Solve PoW challenge di browser"""
        logger.info("Solving PoW challenge...")
        
        solution = await self.page.evaluate("""
            async (challengeData) => {
                const decoded = atob(challengeData.d);
                const challenge = JSON.parse(decoded);
                
                const { a: algorithm, c: challengeHash, m: maxIterations, s: salt, g: signature } = challenge;
                
                async function sha256(message) {
                    const msgBuffer = new TextEncoder().encode(message);
                    const hashBuffer = await crypto.subtle.digest('SHA-256', msgBuffer);
                    const hashArray = Array.from(new Uint8Array(hashBuffer));
                    return hashArray.map(b => b.toString(16).padStart(2, '0')).join('');
                }
                
                const startTime = Date.now();
                
                for (let nonce = 0; nonce < maxIterations; nonce++) {
                    const payload = challengeHash + nonce + salt;
                    const hash = await sha256(payload);
                    
                    if (hash.startsWith('0000')) {
                        const elapsed = (Date.now() - startTime) / 1000;
                        return {
                            algorithm,
                            challenge: challengeHash,
                            number: nonce,
                            salt,
                            signature,
                            elapsed
                        };
                    }
                }
                
                return null;
            }
        """, challenge_data)
        
        if solution:
            logger.info(f"✓ PoW solved! Nonce: {solution['number']} (took {solution.get('elapsed', 0):.2f}s)")
        else:
            logger.warning("✗ Could not solve PoW")
        
        return solution
    
    async def submit_click(self, token: str, solution: dict) -> bool:
        """Submit click via API"""
        logger.info("Submitting click...")
        
        try:
            # Encode solution
            encoded_solution = base64.b64encode(json.dumps(solution).encode()).decode()
            
            # Submit via fetch in browser
            result = await self.page.evaluate("""
                async (token, encodedSolution) => {
                    try {
                        const response = await fetch('https://api.thenanobutton.com/api/captcha', {
                            method: 'POST',
                            headers: {
                                'Content-Type': 'application/json',
                                'Accept': 'application/json',
                            },
                            credentials: 'include',
                            body: JSON.stringify({
                                token: token,
                                turnstileToken: '',
                                p: encodedSolution
                            })
                        });
                        
                        if (response.status === 200) {
                            return { success: true, data: await response.json() };
                        } else {
                            return { success: false, status: response.status, text: await response.text() };
                        }
                    } catch (e) {
                        return { success: false, error: e.message };
                    }
                }
            """, token, encoded_solution)
            
            if result.get('success'):
                data = result.get('data', {})
                self.stats['earned'] = data.get('currentNano', self.stats['earned'])
                logger.info(f"✓ Click successful!")
                logger.info(f"  Balance: Ӿ{data.get('currentNano', 0)}")
                
                if data.get('invitationBonus'):
                    logger.info("🎉 Invitation Bonus received!")
                
                return True
            else:
                logger.error(f"✗ Submit failed: {result.get('status')} - {result.get('text', result.get('error'))}")
                return False
                
        except Exception as e:
            logger.error(f"✗ Submit error: {e}")
            return False
    
    async def click_via_api(self) -> bool:
        """Click menggunakan API langsung"""
        try:
            logger.info("--- Executing API click ---")
            
            # Step 1: Get session
            logger.info("Step 1: Getting session...")
            session_result = await self.page.evaluate("""
                async () => {
                    const response = await fetch('https://api.thenanobutton.com/api/session', {
                        credentials: 'include'
                    });
                    return await response.json();
                }
            """)
            
            token = session_result.get('token')
            if not token:
                logger.error("Failed to get token!")
                return False
            
            logger.info(f"✓ Token obtained: {token[:20]}...")
            
            # Step 2: Get challenge
            logger.info("Step 2: Getting challenge...")
            challenge_result = await self.page.evaluate("""
                async () => {
                    const response = await fetch('https://api.thenanobutton.com/api/c', {
                        credentials: 'include'
                    });
                    return await response.json();
                }
            """)
            
            # Step 3: Solve PoW
            solution = await self.solve_pow(challenge_result)
            if not solution:
                return False
            
            # Step 4: Submit
            return await self.submit_click(token, solution)
            
        except Exception as e:
            logger.error(f"API click error: {e}")
            return False
    
    async def click_button(self) -> bool:
        """Click button di page"""
        try:
            logger.info("Clicking button on page...")
            
            # Try to find and click button
            button_selectors = [
                'button',
                '[class*="button" i]',
                '[class*="click" i]',
                '[class*="tap" i]',
                'div[role="button"]',
            ]
            
            for selector in button_selectors:
                try:
                    button = self.page.locator(selector).first
                    if await button.is_visible(timeout=2000):
                        await button.click()
                        logger.info("✓ Button clicked!")
                        return True
                except:
                    continue
            
            logger.warning("Could not find clickable button")
            return False
            
        except Exception as e:
            logger.error(f"Button click error: {e}")
            return False
    
    async def get_balance(self) -> float:
        """Get balance dari page"""
        try:
            # Try to extract balance from page
            balance_text = await self.page.evaluate("""
                () => {
                    const elements = document.querySelectorAll('*');
                    for (const el of elements) {
                        const text = el.textContent;
                        if (text && text.includes('Ӿ')) {
                            const match = text.match(/Ӿ\s*([\d.]+)/);
                            if (match) return parseFloat(match[1]);
                        }
                    }
                    return 0;
                }
            """)
            
            return balance_text or 0
            
        except Exception as e:
            logger.error(f"Balance error: {e}")
            return 0
    
    async def run(self, max_clicks: int = 10, delay: float = 5.0, use_api: bool = True):
        """Run auto-clicker"""
        logger.info("=" * 60)
        logger.info("THE NANO BUTTON - PLAYWRIGHT BOT")
        logger.info("=" * 60)
        
        # Initialize browser
        await self.init_browser()
        
        try:
            # Navigate to page
            logger.info("Navigating to page...")
            await self.page.goto('https://thenanobutton.com/minerxno')
            
            # Wait for page to load
            logger.info("Waiting for page to load...")
            await self.page.wait_for_load_state('networkidle')
            await asyncio.sleep(5)
            
            # Start clicking
            start_time = time.time()
            
            for i in range(max_clicks):
                logger.info(f"\n--- Click #{i+1}/{max_clicks} ---")
                
                if use_api:
                    success = await self.click_via_api()
                else:
                    success = await self.click_button()
                
                if success:
                    self.stats['success'] += 1
                else:
                    self.stats['failed'] += 1
                
                self.stats['clicks'] += 1
                
                # Wait before next click
                if i < max_clicks - 1:
                    actual_delay = delay + (hash(str(time.time())) % 1000) / 1000
                    logger.info(f"Waiting {actual_delay:.1f}s...")
                    await asyncio.sleep(actual_delay)
            
            elapsed = time.time() - start_time
            logger.info(f"\nCompleted in {elapsed:.1f}s")
            
        except KeyboardInterrupt:
            logger.info("\nStopped by user")
        finally:
            await self.print_stats()
            if self.browser:
                await self.browser.close()
            await self.playwright.stop()
    
    async def print_stats(self):
        """Print final statistics"""
        logger.info("\n" + "=" * 60)
        logger.info("FINAL STATISTICS")
        logger.info("=" * 60)
        logger.info(f"Clicks: {self.stats['clicks']}")
        logger.info(f"Success: {self.stats['success']}")
        logger.info(f"Failed: {self.stats['failed']}")
        logger.info(f"Earned: Ӿ{self.stats['earned']:.7f}")
        logger.info("=" * 60)


async def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='The Nano Button - Playwright Bot')
    parser.add_argument('--clicks', type=int, default=10, help='Number of clicks')
    parser.add_argument('--delay', type=float, default=5.0, help='Delay between clicks')
    parser.add_argument('--headless', action='store_true', help='Run in headless mode')
    parser.add_argument('--ui', action='store_true', help='Use UI clicking instead of API')
    
    args = parser.parse_args()
    
    bot = NanoButtonPlaywrightBot(headless=args.headless)
    await bot.run(
        max_clicks=args.clicks,
        delay=args.delay,
        use_api=not args.ui
    )


if __name__ == '__main__':
    asyncio.run(main())
