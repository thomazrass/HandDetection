"""Two-dimensional One Euro filter for normalized screen coordinates."""
import math
import config

def alpha(cutoff, dt):
    # Compute smoothing factor for exponential moving average
    r = math.tau * cutoff * dt
    return r / (1 + r)

class OneEuro:
    def __init__(self):
        self.timestamp = None

    def reset(self):
        self.timestamp = None

    def update(self, point, now):
        dt = now - self.timestamp if self.timestamp is not None else 0
        
        if not 0 < dt <= config.MOUSE_SAMPLE_TIMEOUT:
            self.position = point
            self.velocity = (0.0, 0.0)
        else:
            # Filter velocity first so small tracking errors don't raise the cutoff.
            weight = alpha(config.EURO_D_CUTOFF, dt)
            
            # x and y new velocities
            new_velocity = []

            for v, x, old in zip(self.velocity, point, self.raw):
                raw_velocity = (x - old) / dt
                difference = raw_velocity - v
                smoothed_velocity = v + weight * difference
                new_velocity.append(smoothed_velocity)

            self.velocity = tuple(new_velocity)
            
            # The faster you move, the more influence the newest coordinates have
            cutoff = config.EURO_MIN_CUTOFF + config.EURO_BETA * math.hypot(*self.velocity)
            
            weight = alpha(cutoff, dt)
            
            old_x, old_y = self.position
            x, y = point

            smoothed_x = old_x + weight * (x - old_x)
            smoothed_y = old_y + weight * (y - old_y)

            self.position = (smoothed_x, smoothed_y)
            
        self.raw = point
        self.timestamp = now
        return self.position
