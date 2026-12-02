from CollideObjectBase import SphereCollideObject
from panda3d.core import Loader, NodePath, Vec3, CollisionHandlerEvent, TransparencyAttrib, Point2, Point3, Shader, TextNode
from direct.task.Task import TaskManager
from typing import Callable
from direct.task import Task
from SpaceJamClasses import Missile, Drone
from direct.gui.OnscreenImage import OnscreenImage, TransparencyAttrib
from direct.gui.OnscreenText import OnscreenText
from direct.interval.LerpInterval import LerpFunc, LerpPosInterval, LerpHprInterval, LerpColorScaleInterval
from direct.interval.IntervalGlobal import Sequence, Parallel, Func
from direct.particles.ParticleEffect import ParticleEffect
import re

class Spaceship(SphereCollideObject):
    def __init__(self, loader: Loader, taskMgr: TaskManager, accept: Callable[[str, Callable], None], traverser, modelPath:str, parentNode: NodePath, nodeName: str, texPath: str, posVec: Vec3, scalevec: float):
        super().__init__(loader, modelPath, parentNode, nodeName, Vec3(0, 0, 0), 1)
        self.taskMgr = taskMgr
        self.accept = accept
        self.modelNode.setPos(posVec)
        self.modelNode.setScale(scalevec)
        self.modelNode.setName(nodeName)
        tex = loader.loadTexture(texPath)
        self. modelNode.setTexture(tex, 1)

        self.taskManager = taskMgr
        self.accept = accept
        self.render = parentNode
        self.SetParticles()
        self.SetKeyBindings()
        self.EnableHUD()

        self.reloadTime = .25
        self.missileDistance = 4000 # Until the missile explodes.
        self.missileBay = 1 # Only one misslile in the missile bay to be launched.
        self.loader = loader

        self.taskMgr.add(self.CheckIntervals, 'checkMissiles', 34)

        self.cntExplode = 0
        self.explodeIntervals = {}

        self.traverser = traverser

        self.handler = CollisionHandlerEvent()
        self.handler.addInPattern('into')
        self.accept('into', self.HandleInto)

        self.normalSpeed = 5
        self.boostSpeed = 10
        self.boosting = False

        self.backflipDistance = 500
        self.backflipDuration = 1.0
        self.backflipping = False
        self.backflipInterval = None

        self.autoLockCooldown = 20
        self.autoLockReady = True
        self.autoMissileSpeed = 5

        self.shieldDuration = 5
        self.shieldCooldown = 30
        self.shieldScale = 2.1
        self.shieldReady = True
        self.shieldActive = False
        self.shieldBlink = None
        self.SetupShield()
        self.lockCooldownStart = 0
        self.shieldCooldownStart = 0
        self.SetupCooldownHUD()
        self.taskMgr.add(self.UpdateCooldownHUD, 'updateCooldownHud',)
        
        
    def Fire(self):
        if self.missileBay:
            travRate = self.missileDistance
            aim = self.render.getRelativeVector(self.modelNode, Vec3.forward()) # The direction the spaceship is facing.
            # Normalizing a vector makes it consistant all the time.
            aim.normalize()
            fireSolution = aim * travRate
            inFront = aim * 150
            travVec = fireSolution + self.modelNode.getPos()
            self.missileBay -= 1
            tag = 'Missile' + str(Missile.missileCount)
            posVec = self.modelNode.getPos() + inFront # Spawn the missile in front of the nose of the ship.
            # Create our missile.
            currentMissile = Missile(self.loader, "./Assets/Phaser/phaser.egg", self.render, tag, posVec, 4.0)
            # "fluid = 1" makes collision be checked between the last interval and this interval to make sure there's nothing in-betwwn both checks that wasn't hit.
            Missile.Intervals[tag] = currentMissile.modelNode.posInterval(2.0, travVec, startPos = posVec, fluid = 1)
            Missile.Intervals[tag].start()
            self.traverser.addCollider(currentMissile.collisionNode, self.handler)
        else:
            # If we aren't reloading, we want to start reloading.
            if not self.taskMgr.hasTaskNamed('reload'):
                print('Initializing reload...')
                # Call the reload method on no delay.
                self.taskMgr.doMethodLater(0, self.Reload, 'reload')
                return Task.cont

    def HandleInto(self, entry):
        fromNode = entry.getFromNodePath().getName()
        print("fromNode: " + fromNode)
        intoNode = entry.getIntoNodePath().getName()
        print("intoNode: " + intoNode)
        intoPosition = Vec3(entry.getSurfacePoint(self.render))
        tempVar = fromNode.split('_')
        print("tempVar: " + str(tempVar))
        shooter = tempVar[0]
        print("shooter: " + str(shooter))
        tempVar = intoNode.split('_')
        print("tempVar1: " + str(tempVar))
        tempVar = intoNode.split('_')
        print("tempVar2: " + str(tempVar))
        victim = tempVar[0]
        print("victim: " + str(victim))
        pattern = r'[0-9]'
        strippedString = re.sub(pattern, '', victim)
        if (strippedString == "Drone" or strippedString == "Planet" or strippedString == "Space Station"):
            print(victim, 'hit at,', intoPosition)
            self.DestroyObject(victim, intoPosition)

        print(shooter + ' is DONE.')
        if shooter in Missile.Intervals:
            Missile.Intervals[shooter].finish()
        elif shooter in Missile.fireModels:
            self.CleanupMissile(shooter)

    def DestroyObject(self, hitID, hitPosition):
        nodeID = self.render.find(hitID)
        nodeID.detachNode()

        self.explodeNode.setPos(hitPosition)
        self.Explode()

    def Explode(self):
        self.cntExplode += 1
        tag = 'particles-' + str(self.cntExplode)

        self.explodeIntervals[tag] = LerpFunc(self.ExplodeLight, duration = 4.0)
        self.explodeIntervals[tag].start()

    def ExplodeLight(self, t):
        if t == 1.0 and self.explodeEffect:
            self.explodeEffect.disable()

        elif t == 0:
            self.explodeEffect.start(self.explodeNode)

    def SetParticles(self):
        base.enableParticles()
        self.explodeEffect = ParticleEffect()
        self.explodeEffect.loadConfig("./Assets/Part-Efx/basic_xpld_efx.ptf")
        self.explodeEffect.setScale(20)
        self.explodeNode = self.render.attachNewNode('ExplosionEffects')
    
    def Reload(self, task):
        if task.time > self.reloadTime:
            self.missileBay =+ 1
            print("Reload complete.")
            if self.missileBay > 1:
                self.missileBay = 1
            return Task.done
        elif task.time <= self.reloadTime:
            print("Reload Proceeding...")
            return Task.cont

    def CheckIntervals(self, task):
        for tag in list(Missile.fireModels.keys()):
            interval = Missile.Intervals.get(tag)
            if interval is not None and not interval.isPlaying():
                self.CleanupMissile(tag)
                continue
            if tag in Missile.expirationTimes:
                Missile.expirationTimes[tag] -= globalClock.getDt()
                if Missile.expirationTimes[tag] <= 0:
                    self.CleanupMissile(tag)
        return Task.cont

    def EnableHUD(self):
        self.Hud = OnscreenImage(image = "./Assets/Hud/Reticle3b.png", pos = Vec3(0, 0, 0), scale = 0.1)
        self.Hud.setTransparency(TransparencyAttrib.MAlpha)
    
    def SetKeyBindings(self):
        # All of out key bindings for our spaceship's movement
        self.accept('space', self.Thrust, [1])
        self.accept('space-up', self.Thrust, [0])
        self.accept('arrow_left', self.LeftTurn, [1])
        self.accept('arrow_left-up', self.LeftTurn, [0])
        self.accept('arrow_right', self.RightTurn, [1])
        self.accept('arrow_right-up', self.RightTurn, [0])
        self.accept('arrow_up', self.UpTurn, [1])
        self.accept('arrow_up-up', self.UpTurn, [0])
        self.accept('arrow_down', self.DownTurn, [1])
        self.accept('arrow_down-up', self.DownTurn, [0])
        self.accept('q', self.RollLeft, [1])
        self.accept('q-up', self.RollLeft, [0])
        self.accept('e', self.RollRight, [1])
        self.accept('e-up', self.RollRight, [0])
        self.accept('f', self.Fire)
        self.accept('b', self.Backflip)
        self.accept('z', self.SpeedBoost, [1])
        self.accept('z-up', self.SpeedBoost, [0])
        self.accept('g', self.AutoLockMissile)
        self.accept('x', self.ActivateShield)
        
    def LeftTurn(self, keyDown):
        if keyDown:
            self.taskManager.add(self.ApplyLeftTurn, 'left-turn')
        else:
            self.taskManager.remove('left-turn')
    
    def ApplyLeftTurn(self, task):
        rate = .5
        self.modelNode.setH(self.modelNode.getH() + rate)
        return Task.cont
    
    def RightTurn(self, keyDown):
        if keyDown:
            self.taskManager.add(self.ApplyRightTurn, 'right-turn')
        else:
            self.taskManager.remove('right-turn')
    
    def ApplyRightTurn(self, task):
        rate = .5
        self.modelNode.setH(self.modelNode.getH() - rate)
        return Task.cont
    
    def UpTurn(self, keyDown):
        if keyDown:
            self.taskManager.add(self.ApplyUpTurn, 'up-turn')
        else:
            self.taskManager.remove('up-turn')
    
    def ApplyUpTurn(self, task):
        rate = .5
        self.modelNode.setP(self.modelNode.getP() + rate)
        return Task.cont
    
    def DownTurn(self, keyDown):
        if keyDown:
            self.taskManager.add(self.ApplyDownTurn, 'down-turn')
        else:
            self.taskManager.remove('down-turn')
    
    def ApplyDownTurn(self, task):
        rate = .5
        self.modelNode.setP(self.modelNode.getP() - rate)
        return Task.cont
    
    def RollLeft(self, keyDown):
        if keyDown:
            self.taskManager.add(self.ApplyRollLeft, 'roll-left')
        else:
            self.taskManager.remove('roll-left')
    
    def ApplyRollLeft(self, task):
        rate = .5
        self.modelNode.setR(self.modelNode.getR() + rate)
        return Task.cont
    
    def RollRight(self, keyDown):
        if keyDown:
            self.taskManager.add(self.ApplyRollRight, 'roll-right')
        else:
            self.taskManager.remove('roll-right')
    
    def ApplyRollRight(self, task):
        rate = .5
        self.modelNode.setR(self.modelNode.getR() - rate)
        return Task.cont
    
    def Thrust(self, keyDown):
        if keyDown:
            self.taskManager.add(self.ApplyThrust, 'forward-thrust')
        else:
            self.taskManager.remove('forward-thrust')
    
    def ApplyThrust(self, task):
        if self.backflipping:
            return Task.cont

        if self.boosting:
            rate = self.boostSpeed
        else:
            rate = self.normalSpeed

        trajectory = self.render.getRelativeVector(self.modelNode, Vec3.forward())
        trajectory.normalize()

        self.modelNode.setFluidPos(self.modelNode.getPos() + trajectory * rate)

        return Task.cont

    def SpeedBoost(self, keyDown):
        if keyDown:
            self.boosting = True
            print("Speed boost activated!")
        else:
            self.boosting = False
            print("Speed boost deactivated.")

    def Backflip(self):
        if self.backflipping:
            return

        self.backflipping = True
        print("Do a flip!")
        startPos = self.modelNode.getPos()
        startHpr = self.modelNode.getHpr()

        backward = self.render.getRelativeVector(self.modelNode, -Vec3.forward())

        backward.normalize()

        endPos = startPos + (backward * self.backflipDistance)

        endHpr = startHpr + Vec3(0, 360, 0)

        self.backflipInterval = Sequence(Parallel(LerpPosInterval(self.modelNode, self.backflipDuration, endPos, startPos = startPos), LerpHprInterval(self.modelNode, self.backflipDuration, endHpr, startHpr = startHpr)), Func(self.FinishBackflip, startHpr))

        self.backflipInterval.start()

    def FinishBackflip(self, startHpr):
        self.modelNode.setHpr(startHpr)
        self.backflipping = False
        print('Nailed it!')

    def AutoLockMissile(self):
        if not self.autoLockReady:
            print("Auto-lock missile is not operative. Please wait.")
            return

        nearestDrone = None
        shortestDistance = float('inf')
        targetScreenPos = None

        for drone in Drone.droneList:
            if drone.modelNode.isEmpty():
                continue

            if not self.render.isAncestorOf(drone.modelNode):
                continue

            cameraPos = self.camera.getRelativePoint(self.render, drone.modelNode.getPos(self.render))

            if cameraPos.getY() <= 0:
                continue

            screenPos = Point2()
            if not self.camLens.project(cameraPos, screenPos):
                continue

            if abs(screenPos.getX()) > 1 or abs(screenPos.getY()) > 1:
                continue

            distance = screenPos.length()

            if distance < shortestDistance:
                shortestDistance = distance
                nearestDrone = drone
                targetScreenPos = screenPos

        if nearestDrone is None:
            print("No drones in sight")
            return

        self.autoLockReady = False
        self.lockCooldownStart = globalClock.getFrameTime()
        print("Tango spotted. Locking on:", nearestDrone.modelNode.getName())

        self.Hud.setPos(targetScreenPos.getX(), 0, targetScreenPos.getY())

        aim = self.render.getRelativeVector(self.modelNode, Vec3.forward())
        aim.normalize()
        posVec = self.modelNode.getPos() + aim * 150
        
        tag = "AutoMissile" + str(Missile.missileCount)
        missile = Missile(self.loader, "./Assets/Phaser/phaser.egg", self.render, tag, posVec, 4.0)
        missile.modelNode.setHpr(self.modelNode.getHpr())
        Missile.expirationTimes[tag] = 2.0
        self.traverser.addCollider(missile.collisionNode, self.handler)

        self.taskMgr.add(self.TrackTarget, tag, extraArgs=[missile, nearestDrone, tag], appendTask = True)
        self.taskMgr.doMethodLater(self.autoLockCooldown, self.ResetAutoLock, "reset auto lock")

    def TrackTarget(self, missile, target, tag, task):
        if missile.modelNode.isEmpty():
            return Task.done

        targetAlive = not target.modelNode.isEmpty() and self.render.isAncestorOf(target.modelNode)
        if task.time > 0.75 and targetAlive:
            missile.modelNode.lookAt(target.modelNode)

        direction = self.render.getRelativeVector(missile.modelNode, Vec3.forward())
        direction.normalize()
        missile.modelNode.setFluidPos(missile.modelNode.getPos() + direction * self.autoMissileSpeed)
        return Task.cont

    def ResetAutoLock(self, task):
        self.autoLockReady = True
        print("Auto-lock missile ready.")
        return Task.done

    def CleanupMissile(self, tag):
        self.taskMgr.remove(tag)  # stops TrackTarget if it's an auto missile
        if tag in Missile.cNodes:
            self.traverser.removeCollider(Missile.cNodes[tag])
            Missile.cNodes[tag].detachNode()
        if tag in Missile.fireModels:
            Missile.fireModels[tag].detachNode()
        Missile.Intervals.pop(tag, None)
        Missile.fireModels.pop(tag, None)
        Missile.cNodes.pop(tag, None)
        Missile.collisionSolids.pop(tag, None)
        Missile.expirationTimes.pop(tag, None)
        print(tag + " removed.")

    def SetupShield(self):
        self.shieldNode = self.loader.loadModel("./Assets/Planets/protoPlanet.x")
        self.shieldNode.reparentTo(self.modelNode)
        self.shieldNode.setName("Shield")
        self.shieldNode.setScale(self.shieldScale)
        self.shieldNode.setTextureOff(1)
        self.shieldNode.setLightOff()
        self.shieldNode.setTwoSided(True)
        self.shieldNode.setTransparency(TransparencyAttrib.MAlpha)
        self.shieldNode.setDepthWrite(False)
        self.shieldNode.setColorScale(0.3, 0.6, 1.0, 0.3)
        self.shieldNode.hide()

    def ActivateShield(self):
        if self.shieldActive:
            return
        if not self.shieldReady:
            print("Forcefield is recharging.")
            return

        self.shieldReady = False
        self.shieldActive = True
        self.shieldNode.setColorScale(0.3, 0.6, 1.0, 0.3)
        self.shieldNode.show()
        print("Forcefield up!")

        self.taskMgr.doMethodLater(self.shieldDuration - 1.5, self.ShieldWarning, 'shield-warning')
        self.taskMgr.doMethodLater(self.shieldDuration, self.DeactivateShield, 'shield-down')

    def ShieldWarning(self, task):
        self.shieldBlink = Sequence(LerpColorScaleInterval(self.shieldNode, 0.25, (0.3, 0.6, 1.0, 0.05)), LerpColorScaleInterval(self.shieldNode, 0.25, (0.3, 0.6, 1.0, 0.3)))
        self.shieldBlink.loop()
        return Task.done

    def DeactivateShield(self, task):
        if self.shieldBlink:
            self.shieldBlink.pause()
            self.shieldBlink = None
        self.shieldNode.hide()
        self.shieldActive = False
        self.shieldCooldownStart = globalClock.getFrameTime()
        print("Forcefield down. Recharging...")
        self.taskMgr.doMethodLater(self.shieldCooldown, self.ResetShield, 'shield-reset')
        return Task.done

    def ResetShield(self, task):
        self.shieldReady = True
        print("Forcefield ready.")
        return Task.done

    def SetupCooldownHUD(self):
        vert = """
        #version 120
        varying vec2 uv;
        void main() {
            gl_Position = gl_ModelViewProjectionMatrix * gl_Vertex;
            uv = gl_MultiTexCoord0.xy;
        }
        """
        frag = """
        #version 120
        uniform sampler2D p3d_Texture0;
        uniform float fill;
        varying vec2 uv;
        void main() {
            vec4 c = texture2D(p3d_Texture0, uv);
            float g = dot(c.rgb, vec3(0.299, 0.587, 0.114)) * 0.6;
            vec4 dim = vec4(g, g, g, c.a * 0.7);
            // uv.y = 0 is the bottom of the icon, so color fills upward
            gl_FragColor = mix(dim, c, step(uv.y, fill));
        }
        """
        shader = Shader.make(Shader.SL_GLSL, vert, frag)

        self.lockIcon = OnscreenImage(image = "./Assets/Hud/missile_icon.png", parent = base.a2dBottomLeft, pos = Vec3(0.2, 0, 0.2), scale = 0.1)
        self.shieldIcon = OnscreenImage(image = "./Assets/Hud/force-field.png", parent = base.a2dBottomLeft, pos = Vec3(0.45, 0, 0.2), scale = 0.1)

        for icon in (self.lockIcon, self.shieldIcon):
            icon.setTransparency(TransparencyAttrib.MAlpha)
            icon.setShader(shader)
            icon.setShaderInput("fill", 1.0)

        self.lockLabel = OnscreenText(text = "[G]", parent = base.a2dBottomLeft, pos = (0.2, 0.03), scale = 0.07, fg = (1, 1, 1, 1), shadow = (0, 0, 0, 1), align = TextNode.ACenter, mayChange = False)
        self.shieldLabel = OnscreenText(text = "[X]", parent = base.a2dBottomLeft, pos = (0.45, 0.03), scale = 0.07, fg = (1, 1, 1, 1), shadow = (0, 0, 0, 1), align = TextNode.ACenter, mayChange = False)

    def UpdateCooldownHUD(self, task):
        now = globalClock.getFrameTime()

        # Auto-lock: ramps up from the moment it was fired
        if self.autoLockReady:
            lockFill = 1.0
        else:
            lockFill = min(1.0, (now - self.lockCooldownStart) / self.autoLockCooldown)

        # Shield: stays empty while active, then ramps up during the recharge
        if self.shieldActive:
            shieldFill = 0.0
        elif self.shieldReady:
            shieldFill = 1.0
        else:
            shieldFill = min(1.0, (now - self.shieldCooldownStart) / self.shieldCooldown)

        self.lockIcon.setShaderInput("fill", lockFill)
        self.shieldIcon.setShaderInput("fill", shieldFill)
        return Task.cont