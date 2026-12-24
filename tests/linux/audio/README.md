# Test audio

`call.flac` and `mic.flac` are the two sides of a simulated call, 27 s each, 16 kHz mono. Each file is silent
except for its own turns:

| Channel | Starts at | LibriSpeech id | Text |
|---|---|---|---|
| call | 1.0 s | 1272-128104-0000 | Mister Quilter is the apostle of the middle classes and we are glad to welcome his gospel |
| mic | 8.5 s | 1272-135031-0003 | The little girl had been asleep but she heard the raps and opened the door |
| call | 14.5 s | 1272-141231-0000 | A man said to the universe sir I exist |
| mic | 20.5 s | 1272-128104-0008 | As for etchings they are of two kinds British and foreign |

`voice.wav` is the first call turn alone. The voice split test makes a second voice from it.

The clips come from the LibriSpeech corpus (dev-clean), by Vassil Panayotov, Guoguo Chen, Daniel Povey and Sanjeev
Khudanpur, under CC BY 4.0: https://www.openslr.org/12. The copy is from the Hugging Face dataset
`hf-internal-testing/librispeech_asr_dummy`.
