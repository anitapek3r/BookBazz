// Away from the page, so the film keeps moving while the tune is made
import { compose } from "./music";

const [left, right] = compose();
self.postMessage([left, right], [left.buffer, right.buffer]);
