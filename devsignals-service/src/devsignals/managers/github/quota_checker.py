import requests
from datetime import datetime, timezone
from typing import Optional, Dict


class QuotaChecker:
    """
    GitHub API Rate Limit Checker.
    
    Provides easy access to rate limit information through properties.
    
    Usage:
        checker = QuotaChecker(token="your_token")
        print(f"Core: {checker.core_remaining}/{checker.core_limit}")
        print(f"Search: {checker.search_remaining}/{checker.search_limit}")
    """
    
    def __init__(self, token: Optional[str] = None):
        """
        Initialize rate limit checker.
        
        Args:
            token: GitHub personal access token (optional)
        """
        self.token = token
        self._rate_limit_data = None
        self._last_check = None
        
        # Fetch rate limits on initialization
        self.refresh()
    
    def refresh(self) -> None:
        """Fetch latest rate limit information from GitHub API."""
        url = "https://api.github.com/rate_limit"
        
        headers = {
            'Accept': 'application/vnd.github+json',
            'X-GitHub-Api-Version': '2022-11-28'
        }
        
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'
        
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        
        self._rate_limit_data = response.json()
        self._last_check = datetime.now(timezone.utc)
    
    # ============================================
    # Core API Properties
    # ============================================
    
    @property
    def core_limit(self) -> int:
        """Maximum requests allowed for Core API (per hour)."""
        return self._rate_limit_data['resources']['core']['limit']
    
    @property
    def core_remaining(self) -> int:
        """Remaining requests for Core API."""
        return self._rate_limit_data['resources']['core']['remaining']
    
    @property
    def core_used(self) -> int:
        """Used requests for Core API."""
        return self._rate_limit_data['resources']['core']['used']
    
    @property
    def core_reset(self) -> datetime:
        """When Core API rate limit resets (datetime object)."""
        timestamp = self._rate_limit_data['resources']['core']['reset']
        return datetime.fromtimestamp(timestamp, tz=timezone.utc)
    
    @property
    def core_reset_in_seconds(self) -> int:
        """Seconds until Core API rate limit resets."""
        now = datetime.now(timezone.utc)
        delta = self.core_reset - now
        return max(0, int(delta.total_seconds()))
    
    @property
    def core_percent_remaining(self) -> float:
        """Percentage of Core API quota remaining."""
        if self.core_limit == 0:
            return 0.0
        return (self.core_remaining / self.core_limit) * 100
    
    # ============================================
    # Search API Properties
    # ============================================
    
    @property
    def search_limit(self) -> int:
        """Maximum requests allowed for Search API (per minute)."""
        return self._rate_limit_data['resources']['search']['limit']
    
    @property
    def search_remaining(self) -> int:
        """Remaining requests for Search API."""
        return self._rate_limit_data['resources']['search']['remaining']
    
    @property
    def search_used(self) -> int:
        """Used requests for Search API."""
        return self._rate_limit_data['resources']['search']['used']
    
    @property
    def search_reset(self) -> datetime:
        """When Search API rate limit resets (datetime object)."""
        timestamp = self._rate_limit_data['resources']['search']['reset']
        return datetime.fromtimestamp(timestamp, tz=timezone.utc)
    
    @property
    def search_reset_in_seconds(self) -> int:
        """Seconds until Search API rate limit resets."""
        now = datetime.now(timezone.utc)
        delta = self.search_reset - now
        return max(0, int(delta.total_seconds()))
    
    @property
    def search_percent_remaining(self) -> float:
        """Percentage of Search API quota remaining."""
        if self.search_limit == 0:
            return 0.0
        return (self.search_remaining / self.search_limit) * 100
    
    # ============================================
    # GraphQL API Properties
    # ============================================
    
    @property
    def graphql_limit(self) -> int:
        """Maximum points allowed for GraphQL API (per hour)."""
        return self._rate_limit_data['resources']['graphql']['limit']
    
    @property
    def graphql_remaining(self) -> int:
        """Remaining points for GraphQL API."""
        return self._rate_limit_data['resources']['graphql']['remaining']
    
    @property
    def graphql_used(self) -> int:
        """Used points for GraphQL API."""
        return self._rate_limit_data['resources']['graphql']['used']
    
    @property
    def graphql_reset(self) -> datetime:
        """When GraphQL API rate limit resets (datetime object)."""
        timestamp = self._rate_limit_data['resources']['graphql']['reset']
        return datetime.fromtimestamp(timestamp, tz=timezone.utc)
    
    # ============================================
    # General Properties
    # ============================================
    
    @property
    def last_check(self) -> datetime:
        """When rate limits were last fetched."""
        return self._last_check
    
    @property
    def is_authenticated(self) -> bool:
        """Whether using authenticated requests."""
        return self.token is not None
    
    @property
    def raw_data(self) -> Dict:
        """Raw rate limit data from GitHub API."""
        return self._rate_limit_data
    
    # ============================================
    # Utility Methods
    # ============================================
    
    def has_capacity(self, requests: int, api: str = 'core') -> bool:
        """
        Check if sufficient quota available.
        
        Args:
            requests: Number of requests needed
            api: API type ('core' or 'search')
            
        Returns:
            True if sufficient capacity available
        """
        if api == 'core':
            return self.core_remaining >= requests
        elif api == 'search':
            return self.search_remaining >= requests
        else:
            raise ValueError(f"Unknown API type: {api}")
    
    def wait_if_needed(self, min_remaining: int = 10, api: str = 'core') -> None:
        """
        Wait if rate limit is too low.
        
        Args:
            min_remaining: Minimum requests that should remain
            api: API type ('core' or 'search')
        """
        import time
        
        if api == 'core':
            if self.core_remaining < min_remaining:
                wait_seconds = self.core_reset_in_seconds + 1
                print(f"⏳ Core API rate limit low ({self.core_remaining} remaining)")
                print(f"   Waiting {wait_seconds} seconds...")
                time.sleep(wait_seconds)
                self.refresh()
        elif api == 'search':
            if self.search_remaining < min_remaining:
                wait_seconds = self.search_reset_in_seconds + 1
                print(f"⏳ Search API rate limit low ({self.search_remaining} remaining)")
                print(f"   Waiting {wait_seconds} seconds...")
                time.sleep(wait_seconds)
                self.refresh()
    
    def __str__(self) -> str:
        """String representation of rate limits."""
        return (
            f"QuotaChecker(\n"
            f"  Core: {self.core_remaining}/{self.core_limit} "
            f"({self.core_percent_remaining:.1f}% remaining)\n"
            f"  Search: {self.search_remaining}/{self.search_limit} "
            f"({self.search_percent_remaining:.1f}% remaining)\n"
            f"  Authenticated: {self.is_authenticated}\n"
            f")"
        )
    
    def __repr__(self) -> str:
        """Developer-friendly representation."""
        return (
            f"QuotaChecker(token={'***' if self.token else None}, "
            f"core={self.core_remaining}/{self.core_limit}, "
            f"search={self.search_remaining}/{self.search_limit})"
        )
    
    def summary(self) -> None:
        """Print detailed rate limit summary."""
        print("=" * 70)
        print("GitHub API Rate Limits")
        print("=" * 70)
        
        print(f"\nAuthentication: {'✓ Yes' if self.is_authenticated else '✗ No'}")
        print(f"Last checked: {self.last_check.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        
        # Core API
        print(f"\nCore API (REST endpoints):")
        print(f"  Limit: {self.core_limit:,} requests/hour")
        print(f"  Used: {self.core_used:,}")
        print(f"  Remaining: {self.core_remaining:,} ({self.core_percent_remaining:.1f}%)")
        print(f"  Resets at: {self.core_reset.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        print(f"  Resets in: {self.core_reset_in_seconds // 60} minutes")
        
        # Progress bar
        bar_length = 40
        filled = int((self.core_used / self.core_limit) * bar_length)
        bar = '█' * filled + '░' * (bar_length - filled)
        print(f"  [{bar}] {self.core_percent_remaining:.1f}% available")
        
        # Search API
        print(f"\nSearch API:")
        print(f"  Limit: {self.search_limit} requests/minute")
        print(f"  Used: {self.search_used}")
        print(f"  Remaining: {self.search_remaining} ({self.search_percent_remaining:.1f}%)")
        print(f"  Resets at: {self.search_reset.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        print(f"  Resets in: {self.search_reset_in_seconds} seconds")
        
        # GraphQL API
        print(f"\nGraphQL API:")
        print(f"  Limit: {self.graphql_limit:,} points/hour")
        print(f"  Used: {self.graphql_used:,}")
        print(f"  Remaining: {self.graphql_remaining:,}")
        print(f"  Resets at: {self.graphql_reset.strftime('%Y-%m-%d %H:%M:%S UTC')}")


# ============================================
# Usage Examples
# ============================================

if __name__ == "__main__":
    print("GitHub Rate Limit Checker Examples")
    print("=" * 70)
    
    # Example 1: Basic usage
    print("\n1. Basic Usage:")
    checker = QuotaChecker()  # No token = unauthenticated
    
    print(f"Core API: {checker.core_remaining}/{checker.core_limit} remaining")
    print(f"Search API: {checker.search_remaining}/{checker.search_limit} remaining")
    
    
    # Example 2: Using properties
    print("\n2. Using Properties:")
    print(f"Core used: {checker.core_used}")
    print(f"Core percent remaining: {checker.core_percent_remaining:.1f}%")
    print(f"Resets in: {checker.core_reset_in_seconds} seconds")
    print(f"Reset time: {checker.core_reset.strftime('%H:%M:%S UTC')}")
    
    
    # Example 3: Check capacity
    print("\n3. Check Capacity:")
    if checker.has_capacity(100, 'core'):
        print("✓ Have capacity for 100 Core API requests")
    else:
        print("✗ Insufficient capacity for 100 Core API requests")
    
    
    # Example 4: String representation
    print("\n4. String Representation:")
    print(checker)
    
    
    # Example 5: Full summary
    print("\n5. Full Summary:")
    checker.summary()
    
    
    # Example 6: With authentication
    print("\n" + "=" * 70)
    print("6. With Authentication (if token provided):")
    TOKEN = ""  # Replace with your token
    
    if TOKEN:
        auth_checker = QuotaChecker(token=TOKEN)
        print(f"Core: {auth_checker.core_remaining}/{auth_checker.core_limit}")
        print(f"Authenticated: {auth_checker.is_authenticated}")
    else:
        print("(Set TOKEN variable to test authenticated access)")
    
    
    # Example 7: Refresh rate limits
    print("\n7. Refresh Rate Limits:")
    print(f"Last check: {checker.last_check.strftime('%H:%M:%S')}")
    checker.refresh()
    print(f"After refresh: {checker.last_check.strftime('%H:%M:%S')}")
    
    
    # Example 8: Monitor during operation
    print("\n8. Monitor During Operation:")
    
    def make_many_requests(num_requests):
        """Simulate making many API requests."""
        checker = QuotaChecker()
        
        print(f"Planning to make {num_requests} requests")
        print(f"Current capacity: {checker.core_remaining}")
        
        if not checker.has_capacity(num_requests):
            print(f"⚠️  WARNING: Insufficient capacity!")
            print(f"   Need: {num_requests}")
            print(f"   Have: {checker.core_remaining}")
            print(f"   Short: {num_requests - checker.core_remaining}")
            return False
        
        print(f"✓ Sufficient capacity")
        return True
    
    make_many_requests(50)
    
    
    print("\n" + "=" * 70)
    print("✅ Examples complete!")